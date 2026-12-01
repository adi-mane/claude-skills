---
name: telemetry-onboarding-assessment
description: Assess a logging, monitoring or SIEM onboarding request against the real cloud estate before answering it: enumerate what exists, diff against what already flows, then estimate volume, feasibility or cost. Use when a team sends log types or sources to enable, for forwarding to Sentinel, Splunk, Log Analytics or an Event Hub, for EPS, ingestion or cost estimates, and when a resource is missing from a portal picker.
---

# Telemetry onboarding assessment

Internal skill. The methodology is client-agnostic; the examples use Azure CLI.

## When to use (full trigger list)

- Another team sends a list of log types, log sources or diagnostic
  categories to enable ("enable these logs", "the security team sent a list
  of log types").
- Asked to forward logs to Sentinel, Splunk, a Log Analytics workspace, an
  Event Hub or any SIEM ("onboard these sources to the SIEM").
- Asked for EPS, ingestion volume or logging cost estimates ("how much will
  this ingestion cost", "estimate the events per second").
- An expected option is missing from a portal picker or dropdown ("this
  resource isn't showing up in the dropdown").

## Why this exists

A telemetry request arrives as a numbered table of log types with a column for
your answer. The format invites you to work down it row by row.

Doing that silently adopts every assumption the sender baked in: that each
listed resource type exists in your estate, that it is in scope, that it
supports the mechanism, and that the logs are currently off. Those are
assumptions about *your* environment made by someone who cannot see it.

Two failures follow, both observed in real work.

Answering a 31-row checklist in its own terms would have produced confident
volume estimates for rows with no underlying resources at all: no firewall, no
application gateway, no function apps. Others pointed at a powered-off cluster
whose audit log is the single largest source when running, and at a resource
type that does not support the mechanism. Enumerating the estate first inverted
the answer. A large fraction of the checklist had no in-scope resources, and
the real volume sat in two rows the sender had not flagged.

Separately, a request to "enable" identity logs turned out to describe logs
that were already flowing to a SIEM workspace in a subscription the requester
could not see. Implementing as asked would have built a second parallel
pipeline for the same data: double egress, double ingestion cost, duplicate
detections, and the one genuinely missing category still missing.

## The order of work

### 1. Enumerate the estate

Before reading the request closely, find out what is actually there.

```bash
az resource list --query "[].type" -o tsv | sort | uniq -c | sort -rn
```

Run it per subscription in scope. This single output resolves most rows of a
typical checklist, because it shows which resource types have zero instances.

### 2. Diff the request against existing configuration

"Enable X" presumes X is off. Verify that before building anything.

Check every applicable scope, because an existing export may live somewhere
the requester cannot see. Tenant scope is the one most often missed:

```bash
# tenant-scope identity logs (Entra ID)
az rest --method get \
  --url "https://management.azure.com/providers/microsoft.aadiam/diagnosticSettings?api-version=2017-04-01" \
  --query "value[].{name:name, ws:properties.workspaceId, eh:properties.eventHubName}"

# per-resource
az monitor diagnostic-settings list --resource "<resource-id>"
```

A destination sitting in another subscription is normal and is exactly the case
that produces duplicate pipelines. Absence of local evidence is not evidence of
absence.

An existing setting is not a working export: resolve its destination ID (the
storage account or workspace may be deleted) and read the newest record there
before counting the source as "already flowing".

**Querying a workspace from a TLS-inspected network** (checked 2026-11-26):
`az monitor log-analytics query` needs an extension, and `api.loganalytics.io`
fails on the intercepting proxy's certificate. The same query through the ARM
proxy works:

```bash
cat > q.kql <<'EOF'
AzureNetworkAnalytics_CL | summarize n=count(), newest=max(TimeGenerated) by bin(TimeGenerated, 1d)
EOF
jq -n --rawfile q q.kql '{query: $q}' > body.json
az rest --method post --body @body.json \
  --url "https://management.azure.com<workspace-resource-id>/api/query?api-version=2020-08-01" \
  --query "Tables[0].Rows"
```

The reply uses capitalised `Tables/Columns/Rows`, and a column aliased `last`
or `first` fails with an opaque "Syntax Error"; pick another alias.

### 3. Confirm the categories exist for each resource type

Category names differ by resource type and drift between API versions. Read
them rather than trusting the names in the request:

```bash
az monitor diagnostic-settings categories list --resource "<resource-id>" \
  --query "value[].name" -o tsv
```

### 4. Classify every row into three buckets

Report all three explicitly. The empty buckets are usually the most valuable
part of the reply, and they vanish if you only answer the rows that worked.

- **No matching resources.** The type does not exist in scope. Say so plainly
  rather than estimating a hypothetical.
- **Out of scope.** Resources exist but are non-production, powered off, in the
  wrong region, or of a type that does not support the mechanism. Name the
  reason; a stopped resource is a deferred cost, not a zero.
- **In scope.** Resources exist, are in scope, and the category is real.

### 5. Estimate only the in-scope bucket

Never return a volume, EPS, or cost figure for a row whose resources you have
not confirmed exist and are in scope. An estimate implies a measurement.

**Measure volume as daily totals over at least 7 days**, not as an average
rate from a short window. Short windows hide batching and daily cycles; one
"confirmed" rate-based figure came out 4x low against 9 days of daily totals.

```bash
az monitor metrics list --resource "<namespace-id>" \
  --metric IncomingBytes OutgoingBytes --interval P1D --aggregation Total \
  --offset 9d --query "value[].{metric:name.value, daily:timeseries[0].data[].total}"
```

Once a consumer reads the stream, outgoing should roughly equal incoming. A
large gap means the consumer is lagging, filtering, or reading twice.

**Re-measure any figure carried from an earlier session** before it goes into
a new deliverable. If the new number differs, tell whoever received the old
one.

**Build the cost model from the bill, not the price list.** Price lists say
what a meter costs if it applies. They don't say which meters a service
actually emits for this usage pattern, what a contract customer pays, or how
free allowances are shared. Pull the actual billed meters for the existing
footprint first (query in `references/cost-from-billing.md`). Use list prices
only for meters with no usage history, and label those figures as list-price
estimates.

### 6. Write the consumer side per consumer

The producer side (diagnostic settings, the stream, retention) is defined by
the platform. The consumer side is defined by each SIEM vendor's connector:
auth model, protocol and port, required permissions, and layout limits such as
one log type per feed or a cap on feeds or partitions. Those limits can cut
against the producer design, so they are design input, not handover detail.

- List every consumer that will read the stream, and open each vendor's own
  connector doc. Don't carry one vendor's model over to the next.
- Record auth, protocol and port, permissions, and layout limits for each.
- Branch the handover per consumer rather than writing one generic block.
- If the consuming team hasn't chosen its integration method, the docs only
  define the options. Write the producer side fully, show the consumer
  options side by side, list the questions that team must answer, and mark
  vendor-specific details as conditional ("if the native feed is used").

## When an option is missing from a portal picker

A picker that filters silently is a lossy view of an API that fails loudly.

Do not enumerate causes from memory. Permissions, resource-provider
registration, tenant, region, and firewall rules are all plausible, and
checking them one by one is slow and inconclusive.

Start read-only. The most common silent filter for diagnostic destinations is
region: an Event Hub destination generally has to be in the same region as the
source resource. Two reads settle it:

```bash
az resource show --ids "<resource-id>" --query location -o tsv
az resource show --ids "<event-hub-namespace-id>" --query location -o tsv
```

If that doesn't explain it, the fastest test is the call the picker would have
made, because the server's rejection names the real constraint, both resources
and both regions in one go:

```bash
az monitor diagnostic-settings create \
  --name probe --resource "<resource-id>" \
  --event-hub-rule "<auth-rule-id>" \
  --logs '[{"category":"<category>","enabled":true}]'
```

**This creates a real diagnostic setting on a live resource. Get explicit
approval before running it.** Show the user the exact command, the target
resource, and the matching delete command, and wait for a yes. If the call
succeeds instead of failing, data starts flowing at once, so delete it
straight away:

```bash
az monitor diagnostic-settings delete --name probe --resource "<resource-id>"
```

Two rules around this:

- **Verify the workaround, do not assert it.** If you propose an alternative
  destination or topology, test it for real once the user approves the
  test, then delete the test artefact in the same operation. A proposed fix
  that was never run is a guess wearing a command's clothing.
- **Clean up.** Any probe resource you create is yours to remove, immediately.

## Before you send the reply

- Did you enumerate the estate before reading the checklist row by row?
- Did you check tenant scope, not just subscription and resource scope?
- Does every estimate correspond to resources you confirmed exist?
- Did you report the empty and out-of-scope rows, not just the answerable ones?
- If anything already flows, did you state the duplicate-ingestion cost risk?
- Is every volume figure a daily total over 7+ days, measured for this reply?
- Does the cost model use billed meters and contract prices, with any
  list-price figures labelled?
- Is the consumer side written per consumer, with unconfirmed choices shown
  as options and open questions?
- Did the user approve every probe that changed configuration, and did you
  delete each one you created?

## Shape of a good reply

Lead with what the checklist got wrong about the estate, because that is the
part the sender cannot discover alone. Then the genuinely missing items. Then
the estimates, scoped to measured resources. A reply that answers 31 rows
faithfully is worth less than one that says which 12 were real.

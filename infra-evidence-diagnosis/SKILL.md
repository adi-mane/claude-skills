---
name: infra-evidence-diagnosis
description: Diagnose cloud and network faults, and answer audit or compliance questions, by measuring the effective state rather than a proxy for it (a cache, a config file, a counter, one rule). Use when testing DNS or private-endpoint resolution, when a rule looks "missing" on one host, on a quota or capacity error, when asked what a subscription costs, when a delivered file or report is reported wrong, for a control question ("is logging enabled"), when a restore or sync "isn't working", before a change request for a two-ended path, before using an empty result or a diff as evidence, before any probe that changes live state, and before declaring a path healthy or broken.
---

# Infrastructure evidence diagnosis

Internal skill. The methodology is client-agnostic.

## When to use (full trigger list)

- Testing name resolution: private endpoints, split-horizon DNS, conditional
  forwarders, hosts-file overrides ("does this resolve privately", "why is
  this leaking to a public IP").
- A firewall, NSG or security-group rule looks "missing" on one host but
  present on another ("this host is missing the rule the others have").
- A quota or capacity error ("quota exceeded", "limit reached", a usage
  counter that looks full, "we hit the public IP quota", "raise the limit").
- What a live subscription costs or will cost.
- Someone reports that a delivered file, export or report is wrong.
- Drafting a response to a security control or compliance point ("is NTP
  configured", "is logging enabled", "is encryption on", "respond to the
  audit point", "is X enabled on all servers").
- A restore, sync or autosave "isn't working".
- Before drafting a change request for a path with two ends (VPN tunnel,
  peering, firewall pair).
- An empty result, "not found", error hint or diff verdict is about to be
  used as evidence.
- Before any probe or script that changes live state, and before declaring
  any infrastructure path healthy or broken.

## Why this exists

Infrastructure rarely lets you look at the thing you care about directly. You
see a cache in front of a resolver, a configuration file in front of a
running service, a counter in front of a set of objects, one rule in front of
an ordered rule set. Each of these is a proxy, and each can disagree with the
reality behind it while looking perfectly healthy.

The failures this skill prevents, all observed in real work:

- A DNS sweep reported every name resolving privately. Re-run with the cache
  flushed per query, three names failed outright and one leaked to a public IP.
  The first pass had measured the cache.
- A missing allow rule was about to be reported as breakage. The full rule set
  showed nothing that denied the traffic, so the gap was latent, not live.
- A quota counter read 9 of 10 while only 3 matching resources existed. An
  unattached reservation held the difference. Raising the limit would have hidden
  the waste permanently.
- A compliance answer nearly cited the configured time server. The effective
  time source was a different provider that outranked it.

## The rule

**Measure the mechanism under test, not something that usually agrees with
it.** For every claim, ask: what produced this answer, and is that the thing
I am asserting about? If the answer came from a cache, a default, a static
override, or a config file, you have measured that, and nothing more.

Read every environment fact from the system itself on the day you report it.
A stored note that "the forwarder is fixed" is a measurement with a
timestamp, not a current fact.

**Record where the probe ran before you read a network result.** Before any
reachability or DNS check, note the probe host and its network position:
which link, whether the VPN or ZTNA client is on, and whether the target
range is routable from there (`route -n get <ip>` on macOS shows the
interface). State that position next to every result. A failed connect from
a host that could never reach the target is not evidence; run it from a host
inside the network or don't cite it. Worked example: an internal 10.x
service was reported as "not answering" from a laptop that was on a guest
link with the corporate client off.

Two more checks on the probe host:

- **Is it the host the affected users run on?** A brief that names "the VM"
  may name the wrong one. For virtual desktops, list host pools, session
  hosts and user sessions (`.../hostPools/<hp>/userSessions`) and match the
  reporting users to a host; for servers, match by the app's logs or
  sign-in records. Worked example: the named VM sat in a peered VNet and its
  test passed, while the users had active sessions that day on a second,
  unpeered desktop pool.
- **Does an intermediary rewrite the destination?** A secure web gateway
  re-resolves by hostname and re-signs TLS, so `curl --resolve host:443:<ip>`
  reaches whatever the gateway picks, not the IP you dialled. Run one control
  where the answer must differ (WAF IP vs origin IP) and compare headers and
  certificate issuer. If they match, the proxy is in the path: move to a
  vantage point outside it, and resolve public DNS over DoH when port 53 is
  rewritten.

## 1. Name resolution behind a cache

**Flush between every sample, not once.** The client resolver cache answers
from earlier lookups, which may have gone by a different route. On Windows,
clear it before *each* query. Tools that talk to a server directly (`dig`,
`Resolve-DnsName -Server`) skip the OS cache, but the server's own cache still
applies. Note which layer each answer came from.

**Address each upstream server explicitly.** The default resolver stack fails
over silently to the next server, so a fault on one server hides behind a
healthy second one. Query every configured server by name:

```powershell
$servers = (Get-DnsClientServerAddress -AddressFamily IPv4 |
            Where-Object ServerAddresses).ServerAddresses | Select-Object -Unique
$name = 'kv-example.vault.azure.net'
foreach ($s in $servers) {
  Clear-DnsClientCache
  try {
    Resolve-DnsName -Name $name -Server $s -DnsOnly -NoHostsFile -ErrorAction Stop |
      Select-Object @{n='Server';e={$s}}, Name, Type, TTL, NameHost, IPAddress
  } catch { "$s -> FAIL: $($_.Exception.Message)" }
}
```

On macOS or Linux: `dig +nocmd +noall +answer @<server> <name> A`. With the
macOS-bundled `dig`, `+nocmd` must come before the server and name, or the
header prints anyway.

**Capture the full answer chain and TTL, not just the final address.** A
genuinely forwarded private-endpoint name shows a CNAME through the
`privatelink` zone and short-to-moderate TTLs. A name that resolves correctly
with **no CNAME and a long, round TTL** (604800 = 7 days is the classic value)
is a hand-made static record. It masks the same fault that breaks its
siblings. It is not evidence that the forwarder works.

Worked example: one DNS server returned SERVFAIL for every name in a
private-link zone except two. Those two had TTL 604800 and no CNAME, while
the forwarded names elsewhere had TTLs of 10–1265 s with CNAMEs. The two were
manual overrides, and the conditional forwarder was missing for all of them.

**Also check the hosts file.** `-NoHostsFile` above excludes it on purpose. If
applications resolve correctly but the per-server sweep fails, a hosts-file
entry is the likely camouflage.

**Find the authoritative zones before reading them.** Private DNS zones get
consolidated into hub subscriptions, so a remembered resource group is a
dated guess. Locate every `privatelink.*` zone with a cross-subscription
Resource Graph query:

```bash
az graph query -q "resources | where type =~ 'microsoft.network/privatednszones'
  | project name, subscriptionId, resourceGroup" --first 1000 \
  --query "data[].[name, subscriptionId, resourceGroup]" -o tsv
```

(`-o table` without `--query data` prints only the paging header.) Read A records from the zones linked to the client-facing
VNet, and diff them against any stored hosts block before reissuing it.
Private endpoints without `customDnsConfigs` don't show up in an endpoint
listing, so the zones, not the endpoints, are the inventory. Then connect to
each private IP directly, bypassing DNS, so a routing gap isn't misread as a
DNS fault.

## 2. Allow/deny rule gaps

A rule present on one host and absent on its sibling looks like drift. It is
only a fault if something actually denies the traffic.

**Enumerate the full ordered rule set, including platform defaults**, and find
the highest-priority rule that matches the flow:

```bash
az network nsg rule list -g <rg> --nsg-name <nsg> --include-default \
  --query "sort_by(@,&priority)[].{prio:priority,dir:direction,access:access,dest:destinationAddressPrefix,port:destinationPortRange}" \
  -o table
```

(`--ids` is rejected by this subcommand. Pass `-g` and `--nsg-name`.) Azure's
defaults include an outbound allow to the internet at 65001, ahead of the
catch-all deny at 65500. So in a default-permit direction, an explicit allow
for internet traffic is redundant unless a custom deny with a lower priority
number shadows it.

**Classify the finding correctly:**

- *Active* — a deny currently matches the flow before any allow. Report it as
  breakage.
- *Latent* — nothing denies today, so the missing allow changes nothing. Report
  it as an inconsistency, and **name the change that would activate it** (for
  example "a deny-internet rule at priority < 65001 would cut this host off
  while its siblings keep working").

**Evaluate the effective, merged set, not the list you happened to open.**
Platforms merge rule sources (subnet and NIC security groups, inherited
policy, built-in defaults plus user config), and each list has a precedence
rule: lowest priority number, first match or last match. Get the merged view
from the platform where one exists, then evaluate the specific flow against
the whole set and quote the rule that decides it:

```bash
az network nic list-effective-nsg --ids "<nic-id>"   # VM must be running
```

Stating access from the first rule that matches, without the precedence
rule and the rest of the list, is a guess. An agent whose first rule read
"allow everything" turned out to ask before edits, because user rules
appended later won under last-match-wins.

The NSG is one layer. Route tables forcing traffic through a firewall
appliance, and the firewall's own policy, can deny what the NSG allows. Say
which layers you checked.

## 3. Quota and capacity errors

A quota counter measures commitments, not objects. When the counter exceeds
what you can enumerate, the gap is a reservation.

**Reconcile three numbers before recommending anything:**

1. The counter:
   ```bash
   az network list-usages --location <region> \
     --query "[?contains(name.value,'PublicIPAddresses')].{name:name.value,current:currentValue,limit:limit}" -o table
   ```
2. The enumerated resources, with what each is attached to:
   ```bash
   az network public-ip list \
     --query "[].{sku:sku.name,ipconfig:ipConfiguration.id!=null,natgw:natGateway.id!=null,prefix:publicIPPrefix.id!=null}" -o table
   ```
   An IP attached to a NAT gateway has no `ipConfiguration`. Check `natGateway`
   before calling one orphaned.
3. Reservation-style objects that consume quota without looking like the
   resource: public IP prefixes (a /29 holds 8 addresses as one object),
   gateway-managed IPs in locked managed resource groups, and capacity
   reservations.
   ```bash
   az network public-ip prefix list -o table
   ```

**Pull the literal error from the activity log**, not the portal's paraphrase:

```bash
az monitor activity-log list --offset 7d --status Failed \
  --query "[?contains(properties.statusMessage||'','Quota')].{time:eventTimestamp,op:operationName.localizedValue,msg:properties.statusMessage}" -o json
```

A preflight error naming `sku SkuNotSpecified` does *not* mean the SKU bucket
is unknown. It still maps to a specific limit, so reconcile against that limit.

**Reclaim before you raise.** If a reservation nothing references explains the
gap, deleting it is the fix. That deletion is a change for the owner to
approve, not something to do mid-diagnosis. Request a quota increase only when
the enumerated, genuinely used resources justify it.

**Quote limits in the unit the service enforces.** A capacity integer in
config is in the service's internal unit. A deployment capacity of 15000 was
reported as "15k tokens per minute" when the unit was 1K, so the real limit
was 15M, and the 1000x error went into memory. Read the enforced value from
the service: rate-limit response headers, or a usage API that returns a unit
field.

```bash
az cognitiveservices usage list -l <region> \
  --query "[].{name:name.value, current:currentValue, limit:limit, unit:unit}" -o table
```

If you can't read the unit, state the number with "unit unverified".

**Cost questions: read what it already costs before pricing what was
named.** For "explain the pricing" or "what will this cost" on a live
subscription, first run an actual-cost query grouped by meter and resource
from the resource group's creation date, and list what the group holds.
Write the answer around what is billing, then add list prices (Azure Retail
Prices API with `currencyCode` for local currency) and the billed-to-list
ratio. Worked example: a brief asked for Power Platform meter prices; 99% of
the bill so far was Azure OpenAI tokens on resources built in the same group
two days earlier, and billed rates ran about 35% below list on every meter.

## 4. Compliance-control responses

A control is satisfied by effective behaviour, not by the presence of a
setting. Gather three layers before drafting:

1. **Configured.** What the setting says.
2. **Effective.** What is actually in force right now.
3. **Enforcement.** Policy-backed, or set once locally and free to drift.

Time sync on Windows shows all three:

```powershell
w32tm /query /source                     # effective source right now
w32tm /query /status | Select-String 'Source|Stratum|Last Successful'
w32tm /query /configuration              # configured; each value is tagged (Local) or (Policy)
Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Services\W32Time\TimeProviders' |
  ForEach-Object { '{0}  Enabled={1}' -f $_.PSChildName, (Get-ItemProperty $_.PSPath).Enabled }
```

The `(Local)` / `(Policy)` suffix on each configuration value is the
enforcement layer, read directly. Several enabled time providers means one
outranks the others. On a VM the hypervisor clock provider typically wins over
a configured NTP server.

Worked example: hosts had `time.windows.com` configured, while the effective
source was the hypervisor clock provider. "NTP is configured against a public
time server" would have been true-sounding and wrong. Report the effective
source as the compliance position, the dormant configuration as a risk (it
takes over if provider priority changes), and local-only enforcement as a
durability finding.

**The configuration an endpoint received is effective state, and often
readable without privilege.** Before asking for root-only logs or an admin
portal export, look for the agent's local policy cache (check permissions;
sniff the format: raw deflate, gzip, base64 inside JSON). Worked example: a
DLP agent's world-readable policy files decoded into exact policy and rule
names, actions and exclusions, and contradicted the brief's claim about which
product caused a block. Check memory for an earlier attribution before
accepting a brief's "we already know X is the cause".

**Scope the control explicitly.** List the assets it applies to. Mark the rest
N/A with a one-line justification (PaaS with platform-managed time, appliances
outside the OS estate, and so on). Never leave "all applicable systems"
undefined, because the undefined part is where the next audit finding lives.

**Inventory counts are bounded twice.** "All subscriptions" and "all
resources" come from access-filtered APIs, so check both bounds before
reporting a count:

1. Tenants that failed authentication drop out of the enumeration with only
   a warning on stderr. Capture it and list those tenants as out of scope:
   ```bash
   az account list --all -o none 2> enum-errors.txt
   ```
2. Inside a container you can see, a count is complete only if your role
   sits at that container's scope or above. Resource-scoped roles show a
   handful of objects in a subscription that holds many more:
   ```bash
   az role assignment list --assignee "<your-object-id>" --all \
     --include-inherited --include-groups \
     --query "[].{role:roleDefinitionName, scope:scope}" -o table
   ```
   Report any count from a partially visible container as a minimum, and say
   so next to the number.

## 5. Restores, two-ended requests and live changes

These adjacent cases follow the same rule. Load `references/adjacent-cases.md`
when any of them comes up; it has the check order and commands.

- **A restore, sync or autosave "isn't working".** Check what was saved
  before blaming the restore. With autosave, a bad state overwrites the good
  one within one interval, and the restore then reproduces it faithfully.
- **A change request for a path with two ends** (VPN tunnel, peering,
  firewall pair, private link). Read both ends live, check whether the
  requested items already exist, and find who executes changes on each side
  from the change history, not from who was copied on the email thread.
- **The user says they made a change you can't see.** Read the control-plane
  write log for that resource type before listing again or asking. A failed
  write leaves no resource behind, and inventory indexes lag.
- **Client tooling against a data plane** (SQL 1433, Kafka 9093, SMB 445).
  Before installing anything, run a timed TCP test from the actual client to
  the target and to a neutral host on the same port. A working control plane
  (HTTPS, ARM) says nothing about the data plane.
- **A probe or script that changes live state.** Read the baseline in the
  same command as the change and restore to that recorded value, not to an
  assumed default. On retry, re-read and act only on the difference; never
  send a create-or-replace (PUT, upsert) to a path you meant to remove.
  Verify against the state you wanted to reach, and re-measure once after
  propagation before calling a change failed.
- **A read-only probe against a shared production source** (linked server,
  OPENQUERY, a busy warehouse). Prefer aggregate shapes (`GROUP BY` with
  `MIN`/`MAX`/`COUNT`) over correlated or self-joins, bound the scan by an
  indexed key, and set a client timeout. Killing the client doesn't stop the
  server-side query: if you abandon a probe, find its session (SQL Server:
  `sys.dm_exec_requests` filtered on your login and host) and end only that
  one.
- **Reusing an existing deployment as a template.** "It exists and people
  use it" proves only the paths that carried traffic. Read its usage history
  per path (classic vs serverless compute, which subnets and routes carried
  flows) before copying the build, and check SOP steps that create
  per-region singletons or shared resources against the provider's limits:
  a second one can displace the first.
- **A reported defect in a delivered file, export or data set.** Diagnose
  against the copy the recipient got (mail outbox or attachment store,
  archive folder, output log), not a rebuild: compare delivered copy,
  current source and the reporter's figures three ways. Open the
  requester's own sample and confirm which system and date produced it; a
  defect in a predecessor system's output is not proof of the same defect
  in yours.
- **State nobody asked for** (a feature already enabled, an object already
  there). Intersect the affected objects with what every tool or POC that
  touched the source landed or logged before calling it baseline. Report the
  match as an inference and ask the owner who did it.
- **Documenting what sits behind an allow-list** (tunnel prefixes, firewall
  objects). Tag every row with its basis: measured from a consumer's run or
  error logs, named in a dated change-request mail, inferred, or unknown.
  Prefer connection logs to secret stores, and carry the tags into the
  deliverable.

## 6. Empty results, error hints and failed captures

An empty result, a "not found", an error hint and a diff verdict are
measurements too, and something other than the mechanism you meant to test
can produce them. Before any "nothing found", "not found", "differs" or
"exists" conclusion, load `references/empty-results-and-captures.md`. It
covers, with worked examples:

1. proving the command ran (stderr kept, exit code checked, shell builtins);
2. a positive control that must match;
3. checking every output in a batch before reading any;
4. probes that print their own zero;
5. testing an error hint against known-negative and known-positive controls;
6. identity tests that don't depend on ordering;
7. "gone" versus "unreachable for someone";
8. checking the identifier the error names, not the fix script's list;
9. refreshing cached inventories and filtering at the server;
10. log sources whose sink exists and has recent records;

plus redacting evidence scripts by value, and silent failures in generated
zsh and PowerShell loops.

## Before you report

Re-read this list against the draft. These rules are easy to follow while
measuring and easy to drop while writing up.

- For every network result: is the probe host and its network position
  (link, VPN on or off, target routable) stated next to it? Is it the host
  the affected users actually used, and did a control rule out a proxy
  rewriting the destination?
- For every "nothing logged" claim: does the log's sink exist, and is its
  newest record recent?
- For every complaint about a delivered artifact: did you compare the copy
  as delivered, not a rebuild?
- For every cost answer: did you read actual cost by meter and resource
  before quoting list prices?
- For every "missing" or "gone" resource: was it read by ID and checked for
  access errors per principal before anyone proposed recreating it?
- For every vendor fix you recommend: does it cover the exact ID in the
  error?

- For every "resolves correctly" claim: was the cache flushed before *that*
  query, and was *each* upstream server asked directly?
- Did you record the answer chain and TTL, and check for static overrides
  (long round TTL, no CNAME, hosts file)?
- For every "missing rule" or "can access" finding: did you evaluate the full
  effective set including defaults under its precedence rule, quote the
  deciding rule, and class it active or latent with the activating change named?
- For every quota claim: do counter, enumerated resources and reservations
  reconcile? Did you quote the literal error, and every limit with its
  verified unit?
- For every count: are failed-auth tenants listed, and are counts from
  partially visible containers marked as minimums?
- Restore fault, two-ended request, unseen change, data-plane path or live
  change: did you follow `references/adjacent-cases.md`?
- For every empty, "not found" or "differs" result: did the command provably
  run (stderr kept, exit code checked, every capture non-empty), and did a
  positive control return something? (`references/empty-results-and-captures.md`)
- For every inference from an error message or status code: does a
  known-negative control get a different answer?
- After a live change: was the baseline read right before it, and was the
  result verified against the authoritative state after propagation?
- For every control answer: are configured, effective and enforcement all
  stated, and is the asset scope explicit, with N/A justified?
- Does each claim say which host, server and layer it was measured from, and
  when? A result from one vantage point does not describe the others.
- Are any facts you relied on carried over from notes rather than measured
  today? Re-measure them or label them.

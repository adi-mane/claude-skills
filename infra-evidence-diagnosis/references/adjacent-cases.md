# Adjacent cases: restores, two-ended requests and live changes

Load this when a restore, sync or autosave "isn't working", before drafting a
change request for a path with two ends, when the user reports a change you
can't see, before building client tooling against a data plane, and before any
probe or script that changes live state. Same rule as the main skill: measure
the effective state first.

## Restore, sync and autosave faults

When "the restore doesn't work", the restore is often working perfectly on a
bad snapshot. With autosave, a broken state overwrites the good one within
one save interval and then restores faithfully every time. Check in this
order:

1. Did the restore run? Look for its side effects and timestamps.
2. Diff what it restored against the expected state.
3. Walk the snapshot history by date and find the last good one.
4. Correlate the transition with an event log (`last reboot`, upgrade logs,
   crash reports).

Only then look at the restore mechanism. In one case, the lost session had
dropped out of every snapshot taken after a reboot, and the restore itself
was fine.

## Change requests for a path with two ends

A VPN tunnel, a peering, a firewall pair or a private link has two ends, often
owned by different teams. A summary of past emails says what people wrote, not
what the path needs. Before drafting the request:

1. Read both ends' live configuration and check whether the requested items
   already exist. A shared address may belong to one end only, and each
   tunnel may keep its own allow list that needs its own change.
2. Find who actually executes changes on each end from the change history,
   not from who was copied on the thread:
   ```bash
   az monitor activity-log list --resource-group <rg> --offset 30d \
     --query "[?!contains(authorization.action||'','/read')].{time:eventTimestamp, caller:caller, op:operationName.localizedValue}" -o table
   ```
3. Resolve the actual source hosts rather than whole ranges.
4. List what the requester hasn't given you (ports, site, direction) as
   explicit asks rather than guessing.

## A change the user made that you can't see

A missing resource can mean "never attempted", "failed" or "not indexed yet".
Only the write log tells these apart. Before listing again or asking the user,
read the control-plane write operations for that resource type, with their
status messages:

```bash
az monitor activity-log list --resource-group <rg> --offset 1d \
  --query "[?contains(operationName.value,'<provider>/<type>/write')].{time:eventTimestamp, status:status.value, caller:caller, msg:properties.statusMessage}" -o table
```

Worked example: the user said a new certificate was uploaded. Listings and the
portal showed nothing new, and the user pointed at an older valid certificate
as "it". The activity log showed every upload had failed with "no private
key", and later showed the one that succeeded, with its exact name. Resource
Graph and similar inventory indexes lag behind the write, so a fresh write can
be missing from them for minutes.

## Data-plane reachability before tooling

Before installing or configuring a client tool that talks to a data plane
(SQL 1433, Kafka 9093, SMB 445, AMQP 5671), test the path from the machine that
will run it, to the target and to a neutral host on the same port:

```bash
nc -vz -w 5 <target-host> 1433
nc -vz -w 5 portquiz.net 1433      # neutral host that listens on every port
```

portquiz.net is a third-party host. From a managed laptop, probing it on
unusual ports can raise IDS or DLP alerts; prefer a neutral host you control
inside the network, and say which one you used.

On Windows: `Test-NetConnection <host> -Port 1433`. If both time out, the
client's egress blocks the port; switch to a server-side path (a service-side
export, Cloud Shell, a runner inside the network) before building anything.
Worked example: a client tool and a private runtime were installed before
anyone found that outbound 1433 was blocked from both candidate machines. The
HTTPS control plane worked throughout, which hid it.

## Changing live state

**Test-and-revert.** Read the current state in the same command as the change,
record it, and restore to that recorded value. A state read earlier in the
session is stale: the user or another process may have moved it since. If the
state differs from what you saw before, stop and ask what changed. Confirm the
effect from the authoritative status or log, not from the command's own
output, which can report a false failure (or a false success, when the target
was already in the requested state).

Worked example: a security agent's CLI toggle was tested with disable, then
enable as the "revert". The user had paused the agent from its UI 30 seconds
earlier, so the disable appeared to work and the "revert" switched back on
something the user had turned off on purpose. The agent's own log showed the
UI action.

**Retries.** On retry, re-read the state and act only on the difference:

1. Stop if the GET fails. On a delete retry, 404 means "already done".
2. Never send a create-or-replace verb (PUT, upsert) to a path you meant to
   remove. A retry that GETs 404 and then PUTs re-creates the thing.
3. Verify by re-reading the parent's state (the app's hostname list, the
   group's member list), not by matching "not found" text. A malformed path,
   such as a loop that passed a whole line as one argument, also returns not
   found, which reads like success.

**After a change, re-measure once before calling it failed.** Front ends and
caches propagate over a minute or two. If a live check disagrees with the
config right after the change, wait, re-measure, and report the settled
result. Worked example: one minute after rebinding 32 hostnames to a new
certificate, 9 still served the old one; a recheck showed all 32 correct.

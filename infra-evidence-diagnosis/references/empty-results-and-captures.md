# Empty results, error hints and failed captures

Load this before using an empty result, a "not found", an error hint or a
diff verdict as evidence. It is section 6 of `infra-evidence-diagnosis`.


An empty result, a "not found", an error hint and a diff verdict are
measurements too, and they fail the same way: something other than the
mechanism you meant to test can produce them. This class recurred four times
in one week:

- Three `log show ... 2>/dev/null` searches returned nothing and nearly
  became "no crash logs". In zsh `log` is a shell builtin, so `/usr/bin/log`
  never ran, and the redirect hid its usage error.
- Remote CLI calls redirected to files hit an intermittent auth failure. Four
  files were written empty and parsed as "nothing there"; the same calls
  worked a minute later.
- `sqlcmd ... > file` rejected a flag combination and wrote nothing, and the
  diff loop reported every view as "DIFFERS".
- A WMI filter lost its quotes crossing bash into an encoded PowerShell
  command. The empty block read as "process not running" while the tool's own
  status, in the same run, showed it running.

Before any "nothing found", "not found", "differs" or "exists" conclusion:

1. **Prove the command ran.** Keep stderr: capture it to a sibling `.err`
   file instead of `/dev/null` or an inline noise filter. Check the exit
   code. Call tools by full path where the shell has a builtin of the same
   name (zsh: `log`), and pass data through a file or `printf '%s'`, not
   `echo`, which interprets backslashes in zsh.
2. **Prove the query could have matched.** Run a positive control first: a
   query that must return something, such as the target process's own launch
   event or a value known to exist. For run-history and audit APIs, widen
   the window to a period known to have activity, follow continuation
   tokens, set an explicit order, and count manual and debug runs as well as
   scheduled ones. Worked example: a pipeline-runs query with no orderBy
   returned nothing and every trigger showed Stopped, which read as "nothing
   ran since the 26th"; the same API with a wider window and orderBy
   returned 9,775 runs, hundreds of them manual. Stopped triggers say
   nothing about manual runs.
3. **In a batch, check every output before reading any.** Each file exists,
   is non-empty and parses. Print byte counts next to every diff or match
   verdict. Retry remote calls on the known auth-error string, and record
   that a retry was needed.
4. **Make probes print their own zero.** Every remote probe emits an explicit
   count or `$null` sentinel, so silence can't pass for "none". Write remote
   scripts to a file through a quoted heredoc (`<<'EOF'`) and encode from the
   file, so the local shell never parses them. Cross-check a negative with a
   second, independent signal before reporting it.
5. **Test an error hint against controls.** Before reading meaning into a
   message, hint or status code, send the same call for a known-negative (a
   name that cannot exist) and a known-positive. If the made-up name gets the
   same answer, the answer carries no information. Worked example:
   `gh api orgs/<org>` answered "needs admin:org scope", which was read as
   "the org exists in this enterprise". A made-up org name got the same
   reply. The same holds for status codes as proof that a URL exists: a
   single-page web portal returns 200 (signed in) or 401 (anonymous) for any
   path, real or made up; prove existence through its catalog or API.
   To attribute an error body to the service it imitates, compare its
   per-request ID across failures and against successful replies: a
   "unique" ID that repeats means a template injected by something in the
   path (a DLP proxy's 403s carried one request_id 63 times in 23 days).
   Client debug timing helps: an instant error is a block, one after a long
   wait is a held request.
6. **Make identity tests independent of ordering.** When testing which
   identity, key or credential a client uses, read the identity the server
   reports for each case. Agent key order, caches and first-match config can
   make a test pass by accident: an `ssh -i keyB` test logged in as account A
   because the config's IdentityFile was offered first.
7. **"Gone" may mean "unreachable for someone".** When told a resource
   disappeared, get it by ID, query the audit log for non-200 responses on
   that ID from any principal, and test its permissions endpoint before
   proposing to recreate it. Report "exists, but unreachable for these
   users" separately from "deleted": recreating drops the grants and history
   that still work and leaves the real fault in place.
8. **Check the identifier the error names, not the fix's own list.** For
   "missing service principal", consent or entitlement errors, take the ID
   from the error text, query the directory for it and for every ID the
   vendor's enable script touches, and diff the two before recommending the
   script. A fix script and its verifier share the same blind spots: both
   can report success on a list that omits the ID in the error. Read the
   vendor's latest enablement doc and open issues for prerequisites the
   script skips (licensing, billing plan, roles).
9. **Refresh cached inventories and filter at the server before claiming
   absence.** `az account list` serves a local cache until `--refresh`, so a
   new subscription looks missing. Client-side filters (`--query
   contains(...)` over a whole directory) time out where a server-side
   `--filter "startswith(displayName,'X')"` returns in seconds. A
   subscription still missing after `--refresh` may be PIM-eligible but not
   activated: read `/providers/Microsoft.Authorization/roleEligibilityScheduleInstances?$filter=asTarget()&api-version=2020-10-01`
   at tenant root before concluding "no access" (activation is a change; ask
   first). `az rest` checks the subscription ID in the URL against its own
   cache and answers "Subscription not found"; use `curl` with a token from
   `az account get-access-token` for subscriptions it hasn't cached. Allow
   a minute after activation before reading AccessDenied as real.
10. **A log source is evidence only if its sink exists and has recent
   records.** "enabled=true" is configuration. Before citing a flow log,
   diagnostic setting or analytics table as negative evidence, resolve the
   sink's resource ID, read the newest record (`max(TimeGenerated)`), and
   check the activity log for recurring failures by the platform identity
   that writes it. Worked example: a hub flow log showed enabled with
   Traffic Analytics on; its storage account had been deleted weeks earlier
   and the table's newest row was 7 weeks old. (Workspace queries from a
   TLS-inspected network: the ARM proxy recipe in
   `telemetry-onboarding-assessment`.)

Scripts you hand to someone else to collect evidence redact by value, not
by key name: mask `Password=`, `Pwd=`, `AccountKey=`, `sig=` and bearer
tokens on every printed line, because connection strings sit under ordinary
keys. Error handlers must never echo file content (a parse-error branch once
printed a whole config file). Scan returned output for secrets before
reading it in full.

Generated loops add their own silent failures. zsh does not word-split an
unquoted `$var` in `for x in $var` (use an array or `${=var}`), so the whole
list arrives as one argument, but it does split unquoted `$(...)` output on
whitespace, so file names with spaces break apart (use `rg -l0 ... | while
IFS= read -r -d '' f`). Capture `rc=$?` on the line right after the command:
a `$(...)` inside the `echo` that reports `$?` resets it to 0, and a hook
that exits 2 reads as a pass. Never name a zsh variable `path` (it is tied
to `PATH`; `read -r kind path` made every later command "not found"). PowerShell 5.1 `ConvertFrom-Json` sends a JSON
array down the pipeline as one object; wrap the call in parentheses.

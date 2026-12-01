---
name: third-party-tool-vetting
description: >
  Vet a third-party tool before installing it or recommending it for a team:
  a skill, plugin, MCP server, CLI, agent framework, AI browser or browser
  extension. Use when asked "is X safe to install", "should we use X", "compare
  these frameworks/tools for the team", "can I use this browser at work",
  before any install from a marketplace or repo, and whenever a tool offers to
  import logins, cookies or sessions from another browser.
---

# Third-party tool vetting

Internal skill. The methodology is client-agnostic.

A README is marketing. What a tool sends over the network, which hooks it
registers and which scripts it runs are in its source. On a managed laptop,
whether it fits depends on where the security agents hook in, not on the
vendor's "supported" list. Read both before you describe what a tool does.

## 1. Get the source without running anything

- One empty directory per tool, outside any project. Never run the
  installer, `npm install`, `pip install`, `uv run` or a setup script while
  vetting.
- If `git clone` times out behind a corporate proxy, the API
  tarball usually works:
  ```bash
  mkdir -p vet/<tool>/src && cd vet/<tool>
  timeout 60 gh api repos/<owner>/<repo>/tarball > src.tgz && tar -xzf src.tgz -C src
  ```
- For a marketplace plugin or skill, read the files the install would place
  (SKILL.md bodies, hooks config, scripts), not only the listing page.

## 2. Read what it would do

Run these on the source and write down what you find, with file and line:

```bash
rg -n -i 'posthog|segment|mixpanel|amplitude|telemetry|analytics|sentry|datadog' src
rg -n -o 'https?://[^ "'"'"')]+' src | sort -u        # every hard-coded endpoint
rg -n -i 'opt.?out|DO_NOT_TRACK|_TELEMETRY|DISABLE_' src   # opt-out switches
```

- **Network calls:** telemetry clients, update or version checks, any
  endpoint that isn't the service the tool exists for. Is it on by default,
  and what switches it off?
- **Hooks:** hooks config (`hooks.json`, `settings.json`, `.claude-plugin/`),
  what each hook runs and on which event.
- **Executed code:** scripts the agent is told to run (search skill and
  command bodies for `python`, `node`, `bash`, `uv run`, `npx`), and
  postinstall scripts in `package.json`.
- **Runtime needs:** Node, Python or uv versions, native binaries.
- Check open issues for "telemetry", "privacy" and "network": they often
  name behaviour the README leaves out.

## 3. On a managed device, measure where the controls hook in

For a browser or a tool that drives one, the question is whether the
endpoint's DLP, EDR and SSO agents see it. Read the machine (macOS paths
shown):

```bash
ls -l "/Library/Google/Chrome/NativeMessagingHosts" "/Library/Microsoft/Edge/NativeMessagingHosts"
ls "/Library/Managed Preferences/"      # managed browser and agent policies
scutil --proxy                          # system proxy, or a tunnel-mode network agent
```

- Native-messaging hosts show which browsers each security agent (DLP, EDR,
  SSO broker) is registered with. A Chromium fork that isn't listed gets
  none of them.
- Managed preferences show browser policies (extension allow lists, remote
  debugging off) that a new browser won't inherit.
- **Reject signal:** any feature that copies passwords, cookies or sessions
  out of the managed browser. That moves authenticated sessions outside the
  controlled path. Prefer tools that drive the managed browser itself.

## 4. Report

For each tool, one short block: what it installs, what it runs, what it sends
and where (default on or off, and the opt-out), how it sits with the endpoint
controls, and a verdict (use, use with the opt-out set, or skip) with the
reason. Say "pure markdown, no scripts or network calls" when that is what
you found. Mark anything you couldn't read as unchecked; don't fill it from
the README.

## Before you hand over

Re-read steps 1-4 and check: nothing was installed or executed, every claim
about network, hooks or scripts cites a file and line, endpoint hooks were
measured on the machine, unchecked items are labelled.

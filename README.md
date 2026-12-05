# claude-skills

Evidence-first skills for Claude Code, for infrastructure, data and document
work. Each one came out of a real mistake: a DNS answer read from a cache, a
join debugged before anyone profiled the table, a design document reviewed
only against itself. The skill makes the agent measure the real thing first.

## Skills

| Skill | Use it when |
|---|---|
| `infra-evidence-diagnosis` | A cloud or network fault, or an audit question: measure the effective state, not a cache, a config file or one rule. |
| `telemetry-onboarding-assessment` | A team asks to send logs to a SIEM: list what exists, compare with what already flows, then estimate volume and cost. |
| `diagnosing-empty-query-results` | A query returns nothing, all NULLs or too few rows: profile counts and columns before you touch the join. |
| `reviewing-design-documents` | Reviewing a design, access model or runbook against the live system, not just for internal consistency. |
| `interface-file-format-change` | Changing a file another system reads (separator, date format, columns, encoding) without breaking the reader. |
| `third-party-tool-vetting` | Before installing a skill, plugin, MCP server, CLI or browser extension: read the source, check its scripts and network calls. |
| `org-guide-writing` | Writing an internal how-to or onboarding guide from a finished setup, with console screenshots. |
| `docx-extras` | Editing an existing Word file as a reviewer would see it: tracked changes and anchored comments. Pairs with Anthropic's `docx` skill. |
| `claude-in-chrome-extras` | Driving Chrome through Claude in Chrome: tab limits, sign-ins, file uploads, reading selected options. |

## Install

Copy a folder into `~/.claude/skills/`:

```bash
git clone https://github.com/adi-mane/claude-skills
cp -R claude-skills/infra-evidence-diagnosis ~/.claude/skills/
```

## Keeping them sharp

These skills were refined from logged observations: when a session hit a gap,
it was written down and folded into the skill at the next review. The
[task-observer](https://github.com/rebelytics/one-skill-to-rule-them-all) skill by Eoghan Henn does that
loop well.

## Licence

MIT

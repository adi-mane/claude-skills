---
name: reviewing-design-documents
description: Review a design, architecture, governance, access-model, or onboarding document against the evidence of record for the system it describes, not just against itself. Use this whenever asked to review, check, or sign off a document someone drafted, such as a BRD, HLD, LLD, runbook, RBAC or access model, governance or DevOps standard, onboarding manual, or Confluence design page, and whenever asked "is this design right" or "anything wrong with this doc". Triggers include "review this doc", "review this design", "check this document", "review the HLD/LLD/BRD", "look over this governance doc", "is this onboarding manual correct", and "give me comments on this draft".
---

# Reviewing design and governance documents

Internal skill. The methodology is client-agnostic.

## Why this exists

Reading a draft on its own finds the defects the author could have found too:
contradictory scopes, broken numbering, a term used two ways. Those are real,
but they are cheap and rarely the reason a design fails.

The expensive defects are the places where the document disagrees with the
system as it actually exists. The author cannot see those from inside the
document, and neither can a reviewer who reads only the document.

The failure this skill prevents, observed in real work: an access and
onboarding manual got a thorough internal review that surfaced a dozen
consistency defects. The two highest-severity findings only appeared after
the draft was cross-checked against documents already sitting in the same
workspace:
- a live-verified access-model write-up showed the draft prescribing a grant
  pattern that had already been recorded as a high-severity audit finding;
- the platform's real group inventory showed that the draft's group-naming
  taxonomy did not match what was deployed.

Neither was visible from the draft alone.

## The ordering rule

**Locate the evidence of record before you read the draft.** If you read the
draft first, its framing becomes your model of the system, and you end up
checking later sources against the draft instead of the other way round.

### Step 1 — Inventory the surroundings

Search the workspace for three kinds of material. Extract the draft's subject
terms first (system name, platform, environment names, group or role
prefixes), then use them in these searches.

**(a) Evidence of record:** documents that describe the live, verified state
of the same system. These include inventories, as-built notes, access models,
audit findings, host and endpoint lists, and exports of real configuration.

```bash
fd -t f -i -e md -e docx -e xlsx -e csv '(inventory|verified|as-built|current|live|audit|access|model|hosts)' .
rg -l -i --type md '(verified|as of 20[0-9]{2}|live-checked|confirmed|audit finding|measured)' .
```

**(b) Prior versions and sibling documents:** earlier drafts, redlines, and
documents covering adjacent scope. A sibling often makes a claim the draft
contradicts.

```bash
fd -t f -i '(v[0-9]+(\.[0-9]+)?|redline|draft|final|old|prev)' . -e docx -e md -e pptx
```

**(c) Review trail:** comment files, open-items lists, decision logs, meeting
minutes, clarification emails. These show what has already been disputed or
decided.

```bash
fd -t f -i '(review|comment|open.?items|decision|clarification|issue|mom)' .
```

`rg` cannot read `.docx`. To search Word files by content, convert them on
the fly:

```bash
fd -t f -e docx . -x sh -c 'pandoc -t plain "$1" 2>/dev/null | rg -q -i "<subject term>" && echo "$1"' _ {}
```

If the draft lives in a wiki and Atlassian tools are available, run a CQL
search for the same subject terms in the owning space, e.g.
`space = "<KEY>" AND text ~ "<subject term>" ORDER BY lastmodified DESC`.
Also check the page's own history and comments.

Also check memory or notes files for recorded facts about the system. Treat
each one as a measurement with a date, not a standing truth.

### Step 2 — Read the evidence, then the draft

Read the evidence of record first and write down the claims it makes: names,
scopes, counts, patterns it flags as wrong. Then read the draft with that list
open, and mark every point where the draft asserts something the evidence
covers.

Compare status as well as substance. When the draft is minutes or a status
report written by the implementing party, look up every item it calls
agreed, finalized or closed in the decision log, and flag any status that is
ahead of the record, with who owns the decision and whether their action is
closed. Minutes can advance a decision without its owner: one vendor MoM
recorded a design as "finalized and agreed" while the decision log still
held three open options, and the previous day's minutes had given the client
the action to decide. A content-only check reported a match. The decision
log, not the minutes, is the record.

**Comparing two versions of a register** (decision log, risk register, open
items): match rows on their text, not their row number or S.No, because rows
get reordered and IDs duplicated. For every row newly marked Closed, read its
text for contradictions ("remains open", "POC in progress", "covered under
#N") before counting it, and re-resolve cross-references after renumbering.
Recount statuses yourself, and check any count quoted in a brief against the
source message. Observed: a diff keyed on S.No reported almost every row
changed; the Closed rows included a running POC and a row whose text said
"remains open"; and a brief's "20+ decisions closed" was the total, not the
week's delta.

### Step 3 — Classify every finding into one of two classes

Keep the classes separate in the output. They have different owners and
different fixes.

| Class | What it means | Source to cite |
|---|---|---|
| **Contradicts verified reality** | The draft says X; the system (per evidence of record) is Y, or X is a pattern already flagged as a defect | The evidence document, section or row, and its date |
| **Internally inconsistent** | The draft disagrees with itself: scope, numbering, terminology, a table vs. its prose | The two locations in the draft |

Order by severity within each class, and put "contradicts verified reality"
first. The author can fix internal consistency alone; the other class needs
someone to decide which side is wrong, and sometimes the evidence is the
stale one. Say which you think it is and why.

When a claim has no evidence either way, say so. Don't fill the gap with
what the system probably looks like.

## When there is no evidence of record

Say so at the top of the review, in one line: "No live-state documentation
found for this system; this review checks internal consistency only." Then
lower the confidence of every "this is correct" judgement accordingly. Never
present an internal-consistency pass as a full review. The reader will assume
the harder check was done.

If the evidence could be generated cheaply (a group list, a config export),
name the command or query that would produce it, so the reader can close the
gap.

## Reviewing your own draft

When the skill is applied to a technical document you wrote, the evidence of
record is the sources you read, and memory is not one. List every external
technical claim (vendor or engine behaviour, limits, defaults), attach the
page or document read in this session that supports it, and mark the rest
"unverified" in a closing Verification section. Check database-wide or
platform-wide side effects separately from per-object ones. Observed: a
CDC/CT note written partly from memory had one claim with no source, one
ambiguous line, and missed whole-database restrictions (online index
operations, an ADR conflict); its counts, recomputed from saved evidence
files, were all correct.

## Who consumes the review changes the format

Establish this before writing. It decides the artefact, not just the tone.

- **The author, to revise:** a redline or tracked changes in the draft, with
  a short list of the reality-contradictions that need a decision.
- **A reviewer or approver, commenting on someone else's draft:** anchored
  comments on the specific passages, and a summary table ordered by
  severity. Don't rewrite their text.
- **A sign-off or management audience:** a one-page memo that gives the
  verdict (approve, approve with conditions, reject), the blocking findings
  with sources, and the conditions. Detailed findings go in an appendix.

If you can't tell which one it is, ask. A redline delivered to someone who
needed a sign-off memo gets redone.

## Before you report

Re-read this list against what you are about to deliver. These rules are
easy to follow while investigating and easy to drop while writing up.

- Did you search for evidence of record before reading the draft, using all
  three categories?
- Does every "contradicts verified reality" finding cite a source, with its
  date?
- Are the two classes kept separate, with reality-contradictions first?
- For minutes or status reports: is every "agreed / finalized / closed"
  status checked against the decision log, not only the content?
- If no evidence of record was found, does the review say so at the top?
- For each disagreement, did you consider whether the evidence, rather than
  the draft, is the stale one?
- Does the format match who will consume it?
- Did you avoid asserting how the system "probably" works where nothing was
  measured?
- Register versions: were rows matched by text, and every newly Closed row
  read for contradictions?
- Your own draft: does every external technical claim cite a source read
  this session, with the rest listed as unverified?

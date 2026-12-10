---
name: diagnosing-empty-query-results
description: Diagnose why a query returns no rows, all-NULL columns, or far fewer matches than expected, in the right order — cardinality and column profiling before join semantics. Use this whenever a SQL, Spark, or dataframe result comes back empty or unexpectedly NULL, whenever a join "isn't working", whenever you are about to revise join predicates or casting to fix missing data, and whenever you are assessing whether a source table is fit to build a report on. Also use it before implementing against an unfamiliar table, since the same checks establish whether the data is usable at all. Triggers include "the join returns nothing", "these columns are all null", "no rows matched", "why is this empty", "the report is blank", and "is this table populated".
---

# Diagnosing empty or NULL query results

Internal skill. The methodology is client-agnostic.

## Why this exists

When a join returns nothing, the tempting move is to interrogate the join.
Leading zeros, type mismatches, an inverted hierarchy, a filter that is too
strict: all plausible, all cheap to test, all reasoning about the *logic*.

That ordering is backwards. If either side of the join is empty, or the
columns you are reading are blank, every statement about join correctness is
unfalsifiable. You can revise predicates indefinitely and each revision will
look equally wrong, because the result is empty for a reason the predicate
cannot reach.

The failure this skill prevents, observed in real work: three rounds of join
revision, including a `try_cast` normalisation and a relaxed category filter,
against a child table that had zero rows in it.

## The ordering rule

Order diagnostics by how many hypotheses each one eliminates per query.

A row count is one cheap query and it eliminates an entire class of
explanations at once. A semantic argument about join keys eliminates one
hypothesis and costs you a round trip plus a rewrite. So measure first, and
only reason once measurement has stopped explaining the result.

Work the ladder in order. Stop at the first rung that explains the symptom.

### Rung 0 — Did the query run at all?

An empty result from a query that never executed looks exactly like an empty
table. Observed in real work: `sqlcmd ... > file` rejected a flag combination,
wrote nothing, and a diff loop reported three view definitions as different
from the repo. Before reading any empty result or comparison verdict:

- Keep stderr visible and check the exit code (`sqlcmd -b`, or `|| echo FAILED`).
- For captures to files, check each file is non-empty and parses, and print
  its byte count next to the verdict.
- Run a positive control: a query that must return a row, such as a key
  value you know exists.
- When a lookup runs against a dump or export rather than the live table,
  confirm the snapshot is complete first: its row count against `COUNT(*)`
  at the source, and the tail of the file for a truncation marker. Observed:
  an account master dumped with a 6,000-row cap (the table had 6,559) made
  every label sorting after the cut look like "account does not exist"; the
  helper's "(N rows, truncated)" line was the last line, and nobody read it.

- Script clients can split a batch on every `;`, even inside a procedure
  body, and skip a final statement that has no terminator, with exit 0 and
  no output. Observed: an ALTER PROCEDURE broke at the first `;` of its body
  and failed, while the trailing SELECT ran on its own and printed 185 rows,
  which looked like partial success. Before DDL through an unfamiliar
  client, run a probe that must fail loudly if executed (a RAISERROR in the
  same wrapping); send multi-statement DDL as one quoted literal
  (`sp_executesql` or the platform's equivalent) with an explicit
  terminator; afterwards read the object's modify date and definition
  instead of trusting the exit code.

Shell and remote-capture failures (shell builtins, hidden stderr, intermittent
auth over SSH) are covered in
`infra-evidence-diagnosis/references/empty-results-and-captures.md`.

### Rung 0.5 — "The delivered file is missing rows"

When a reader says a file or report is short, settle what the file is before
querying anything:

1. Map each file to the data dates it carries, not its name or send date (a
   file stamped with the send date may hold the previous day).
2. Where the producer aggregates, compare per-key totals as well as counts:
   fewer lines with equal totals is aggregation, not loss.
3. Open the file the way the reader does (their tool, separator, quote
   handling). A separator change makes Excel show each line in one column,
   and a stray leading quote breaks quote-aware parsers (Python `csv` read
   31 of 175 rows; LibreOffice read all). Label a proxy parser's result as
   a proxy.

### Rung 1 — Existence and cardinality

Count rows in **every** table in the chain, not just the one you suspect.

```sql
SELECT 'parent' AS t, COUNT(*) FROM parent
UNION ALL SELECT 'child', COUNT(*) FROM child
UNION ALL SELECT 'lookup', COUNT(*) FROM lookup;
```

A zero here ends the predicate work: no join fix can return rows from an empty
table. Before calling it an ingestion gap, rule out the cheap non-ingestion
causes: you're connected to the wrong environment, catalog or schema, or
you're reading a view or a login that filters rows (row-level security, a
WHERE inside the view). Then the problem is upstream, not in your query.

**An empty ingested table is a property of the extraction, not yet of the
source.** Before accepting "empty at source":

1. Read the load mode and watermark column from the pipeline metadata, and
   the source row count the pipeline's own audit recorded for that run.
2. Compare with a control: another partition or tenant that loads the same
   table in full.
3. Look for proof of existence elsewhere: header rows without items, foreign
   keys in a loaded table that point at the empty one.
4. Separate genuine absence (module or version not in use) from filter
   faults, and say which source environment (QA or production) "empty" was
   measured in. Also check for watermarks that have run past today.

Observed: 41 of 67 tables an ingestion team called "empty at source" held
data. They were delta-loaded on a date column that is constant or blank in
the source (a validity start of 0001-01-01, an unused due date), so every
run extracted 0 rows and logged Succeeded.

**A catalog proves existence, not population, and not absence.** An
inventory or readiness list that says "present" or "ingested" needs row
counts per partition in both the raw and curated layers, with a loss flag
(curated under 50% of raw); `information_schema` alone once reported 103
empty curated tables as present. A replicated source catalog (an ERP's own
table directory, say) is itself data that can be incomplete: probe it with
3 to 5 objects you know exist before using it. One such catalog lacked core
tables that certainly exist, so it could confirm a table but never prove one
absent.

### Rung 2 — Key overlap

Non-empty tables can still share no keys. Measure the overlap directly rather
than inferring it from a failed join. Count distinct keys, not rows: with
one-to-many matches, `COUNT(*)` over the join counts joined rows, which
inflates the base and the match rate together.

```sql
SELECT
  COUNT(DISTINCT p.key)                     AS parent_keys,
  COUNT(DISTINCT c.key)                     AS matched_keys,  -- c.key = p.key wherever it matched
  ROUND(100.0 * COUNT(DISTINCT c.key)
        / NULLIF(COUNT(DISTINCT p.key), 0), 2) AS match_pct,
  COUNT(*)                                  AS joined_rows    -- above parent row count = fan-out
FROM parent p LEFT JOIN child c ON p.key = c.key;
```

A low-but-nonzero match rate often comes from a formatting mismatch (padding,
case, trailing whitespace, type coercion). It can also be a real partial
load, where only some periods, company codes or partitions arrived. Tell them
apart by putting a sample of unmatched parent keys next to the nearest child
keys. If they differ only in format, normalising keys is a reasoned fix. If
the child simply lacks them, it's a load gap.

### Rung 3 — Column usability

This rung is the one most often skipped, and it catches a failure that every
structural check passes.

A table can be present, hold millions of rows, and resolve foreign keys at
99%, while carrying none of the values you actually read. Observed in real
work: the matched rows held neither the leaf identifier nor the pointer to the
next hierarchy level. The table was structurally hollow. Present, populous,
key-resolvable, and useless.

So profile the specific columns the query consumes, per column, not per row:

```sql
SELECT
  COUNT(*) AS rows,
  COUNT(leaf_id) AS leaf_id_present,
  COUNT(NULLIF(TRIM(next_level_ptr), '')) AS ptr_present
FROM child;
```

Blank strings are not NULL and will pass a naive `COUNT(col)`. Check for both.

**Before handing a code list or "exact values" to another team, profile
outside the source's collation.** A case-insensitive, trailing-space-blind
`GROUP BY code, text` merges variants that break the receiver's join.
Observed: 23 codes carried two different texts on different rows; only an
exact-string regroup in Python showed them. Count distinct texts per code
with a binary comparison; never strip or normalise values in the builder
(flag edge spaces, tabs, double spaces and non-ASCII dashes instead); write
values as text cells; and hand over the stored key columns, not composite
labels.

**Existence, cardinality, and usability are three separate properties.** Each
has to be measured on its own. Passing rung 1 tells you nothing about rung 3.

**Profile at the system of record, not at an export.** Every hop through an
untyped format (CSV, a spreadsheet, a text dump) can invent nulls and types.
Observed in real work: a profile run on a CSV export recorded cost and vendor
columns as "100% literal 'NULL' text". The live database held no such strings;
the export tool had written NULL as text. In the same pipeline, a lakehouse
load inferred cost columns as DATE and STRING from the CSV, and those types
were later written into downstream instructions as facts about the source.
If a profile ran on an export, label it with that scope and re-run it on the
source before it feeds documentation, instructions or code. When a pipeline
must pass through a text format, load with an explicit schema taken from the
source (for example, from the cursor's column metadata) instead of inference.

### Rung 4 — Join semantics

Only now. With both sides known non-empty, keys known to overlap, and the
consumed columns known to carry values, a wrong result really is a logic
problem, and the usual suspects become worth testing: predicate direction,
hierarchy orientation, filter strictness, cast behaviour, join type.

## Hierarchies need per-level verification

For nested or multi-level sources, verify each level independently. Parent
keys resolving into child rows says nothing about whether those rows carry the
fields the leaf level is supposed to hold. Run rung 3 at every level you
traverse, not just the one you start from.

## Partitioned data: never generalise from one partition

When the same logical table exists across many schemas, catalogues, tenants,
or regions, a measurement taken on one of them describes *that one*.

Observed failure: a row count in a single schema produced the conclusion "the
table is empty", stated as a property of the whole estate. A later sweep found
4 of 11 schemas were populated, forcing a public correction.

Sweep the whole set before characterising a gap:

```sql
-- adapt to the platform's catalogue views
SELECT table_schema, (SELECT COUNT(*) FROM ...) AS rows
FROM information_schema.tables
WHERE table_name = 'child';
```

Where a loop is needed, generate one query per partition and union the
results, so the output is a table of partitions and counts rather than a
single number that hides the variation.

State findings with their scope attached. "Empty in schema X" and "empty
everywhere" are different claims, and only one of them was measured.

## Probe queries: couple as little as possible

Every rung above is a probe, and a probe should fail only for the reason
you are testing. When exploring system catalogs or any schema you have not
confirmed yet, select the columns raw and let the client format the output.
Don't build pretty strings during discovery (`'state: ' + col1 + ' | ' + col2`).

Observed failure: two probes in a row died on a low-privilege login and
answered nothing. The first referenced a documented catalog column the login
could not see. The second joined two catalog views whose text columns had
different collations, and the `+` operator refused to combine them. Neither
failure had anything to do with the question, and the raw columns answered
it on the next try. Concatenation had turned independent facts into one
expression that failed as a unit.

Corollaries:

- A column being documented does not guarantee it exists or is visible to
  your login. Check the catalog's own column list (on SQL Server,
  `sys.all_columns` for the view) before relying on one.
- Prefer the dedicated catalog view for a feature over a flag column on a
  general view. It is more likely to be exposed and to carry the detail you
  need.
- Save string formatting for final human-facing output, over a schema you
  have already confirmed.

## Before you report

Re-read this list against what you are about to say. These rules are easy to
follow while investigating and easy to drop while writing up.

- Did the query provably run: stderr visible, exit code checked, every capture non-empty, a positive control returning a row?
- If the lookup ran against a dump or export, did you confirm it is complete (row count vs source, no truncation marker)?
- For a "file is short" complaint: did you map the file to its data dates, compare totals, and read it the way the reader's tool does?
- For DDL or a change: did a must-fail probe prove the batch ran, and did you read the object back?
- For a value list another team will join on: was code-to-text cardinality checked with an exact comparison, values unnormalised?
- Did you count rows in every table in the chain, or only the suspect one?
- For an empty ingested table: did you check the load's filter and watermark, a full-load control, and referencing rows before calling it empty at source?
- Did a catalog or `information_schema` listing stand in for row counts, or for proof that something is absent?
- Did you measure key overlap with distinct keys, not joined rows?
- Did you profile the consumed columns, or stop at the row count?
- Was every profile run at the system of record, or is an export's finding labelled as such?
- If the source is partitioned, did you measure every partition?
- Did any probe fail for a reason unrelated to the question (a missing column, a collation clash, string formatting)? If so, re-run it with raw columns before drawing a conclusion.
- Does each claim carry the scope it was actually measured at?
- Are you recommending a join fix for something a measurement already explained?

## When the answer is "the data is not there"

That is a finding, not a failure, and it is usually more valuable than a
working query would have been. Report which rung failed, the measurement that
showed it, and the scope of the claim. Then say what would have to change
upstream, rather than offering a query that cannot work.

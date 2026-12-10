---
name: docx-extras
description: Companion to the docx skill for editing an EXISTING Word document as a reviewer would see it — redlining with tracked changes, turning change tracking on for the recipient, and placing or verifying anchored comments. Use it together with docx whenever you split runs to insert <w:ins>/<w:del>, whenever a redline must survive review in Word, whenever you add comments anchored to specific passages, and whenever you verify that edits or comment markers landed correctly. Triggers include "redline this", "track the changes", "mark up the document", "add review comments", "turn on track changes", and "show every edit".
---

# docx extras — redlining and comments

Internal skill. The methodology is client-agnostic. Holds only what the docx
skill does not already say; load both.

## Why this exists

Two defects passed every check the docx workflow prescribes:

- A redline rebuilt each split run from `rPr` + text. Runs also hold
  non-text children — `<w:br/>`, `<w:tab/>`, `<w:lastRenderedPageBreak/>`,
  field characters — and those were silently dropped. `validate.py
  --original --author` still reported **All validations PASSED**: it compares
  rendered text and authorship, and a lost line break carries no text.
- A comment-placement check printed one row per paragraph using `find()`. Two
  comments had resolved to the same paragraph, so the listing showed 28 rows
  for 29 comments, and the collision read as a missing marker.

## Tracked changes

### Split runs without losing children

When you wrap part of a `<w:t>` in `<w:ins>`/`<w:del>`, every non-`rPr`
sibling of that `<w:t>` must survive on the correct side: children before it
go into the prefix run, children after it into the suffix run.

```python
import copy
from lxml import etree
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
q = lambda t: f"{{{W}}}{t}"

def split_run_tracked(run, t_el, start, end, new_text, author, date, rid):
    """Replace t_el.text[start:end] with new_text as a tracked change,
    carrying every non-rPr sibling of t_el into the prefix/suffix run."""
    rpr = run.find(q("rPr"))
    kids = [k for k in run if k.tag != q("rPr")]
    i = kids.index(t_el)
    before, after, text = kids[:i], kids[i+1:], t_el.text or ""
    def mk(children=(), txt=None, tag="t"):
        r = etree.Element(q("r"))
        if rpr is not None: r.append(copy.deepcopy(rpr))
        for c in children: r.append(copy.deepcopy(c))
        if txt:
            t = etree.SubElement(r, q(tag)); t.text = txt
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        return r
    def wrap(tag, r, n):
        w = etree.Element(q(tag), {q("id"): str(n), q("author"): author, q("date"): date})
        w.append(r); return w
    pieces = [mk(before, text[:start])]
    if end > start: pieces.append(wrap("del", mk(txt=text[start:end], tag="delText"), rid))
    if new_text:    pieces.append(wrap("ins", mk(txt=new_text), rid + 1))
    suffix = mk(txt=text[end:])
    for c in after: suffix.append(copy.deepcopy(c))
    pieces.append(suffix)
    parent = run.getparent(); pos = parent.index(run)
    parent.remove(run)
    # Drop prefix/suffix runs left holding only rPr. Never test <w:del>/<w:ins>
    # this way: a wrapper always has exactly one child, its run.
    empty = 0 if rpr is None else 1
    keep = [p for p in pieces if p.tag != q("r") or len(p) > empty]
    for k, p in enumerate(keep):
        parent.insert(pos + k, p)
```

### Verify at two levels, not by the validator alone

Still run `validate.py --original --author`, but it cannot see dropped
non-text content. Two further checks catch what it misses. Each covers a
different layer, so run both.

**Text level: round-trip.** Rejecting every change must give back the
original text, and accepting every change must show exactly the intended
edits.

```bash
pandoc -t plain original.docx -o orig.txt
pandoc --track-changes=reject -t plain redlined.docx | diff orig.txt - && echo "reject: CLEAN"
pandoc --track-changes=accept -t plain redlined.docx | diff orig.txt -   # only your edits
```

A reject diff that joins two lines (`Alpha line oneBeta line two`) is a
dropped `<w:br/>`. Any reject diff at all is a defect, whatever the validator
said. But a clean text diff only proves the *text* survived. Plain text can't
show fields, bookmarks, hyperlinks, drawings, section breaks, relationships
or other package parts.

**Package level: parts and structure.** Compare the two packages directly:

```python
import re, zipfile
o, r = zipfile.ZipFile("original.docx"), zipfile.ZipFile("redlined.docx")
on, rn = set(o.namelist()), set(r.namelist())
print("parts added:", sorted(rn - on), "removed:", sorted(on - rn))
for n in sorted((on & rn) - {"word/document.xml"}):
    if o.read(n) != r.read(n): print("changed part:", n)
od, rd = (z.read("word/document.xml").decode("utf-8") for z in (o, r))
for tag in ["w:fldChar", "w:instrText", "w:fldSimple", "w:bookmarkStart", "w:bookmarkEnd",
            "w:hyperlink", "w:drawing", "w:sectPr", "w:tbl", "w:footnoteReference",
            "w:commentRangeStart", "w:br", "w:tab"]:
    a, b = (len(re.findall(rf"<{tag}[\s>/]", x)) for x in (od, rd))
    if a != b: print(f"{tag}: {a} -> {b}")
```

Read the output against what you meant to do:

- A removed part, or a structural count that **drops**, is a defect.
- A count that rises has to match content you inserted.
- Changed parts have to be explained. `word/settings.xml` changes when you add
  `trackRevisions`. Adding comments adds `word/comments.xml` and changes
  `[Content_Types].xml` and `word/_rels/document.xml.rels`. Any other changed
  part means something else was rewritten, often by a library re-serialising
  XML it didn't need to touch.
- Run it on your script's output before anyone saves the file in Word. A Word
  save rewrites styles, numbering, fonts and docProps, and adds or drops the
  hidden `_GoBack` bookmark, which buries real defects in noise.

This still doesn't prove that every anchor sits in the same place, so a
bookmark or comment range can move inside its paragraph unnoticed. For a
document going to an external party, open it in Word, use Reject All, and
spot-check the fields and cross-references.

### Turn tracking on for the recipient

The docx skill covers the change markup. To make Word keep tracking the
reviewer's own edits, add `<w:trackRevisions/>` to `word/settings.xml`.
The obvious guess `<w:trackChanges/>` is not in the schema and fails
validation. Position is enforced by `CT_Settings`: directly after
`revisionView` (if present), before `doNotTrackMoves` … `defaultTabStop`.

```python
from lxml import etree
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
q = lambda t: f"{{{W}}}{t}"
AFTER = ["doNotTrackMoves", "doNotTrackFormatting", "documentProtection",
         "autoFormatOverride", "styleLockTheme", "styleLockQFSet", "defaultTabStop"]
tree = etree.parse("unpacked/word/settings.xml"); root = tree.getroot()
if root.find(q("trackRevisions")) is None:
    anchor = next((root.find(q(n)) for n in AFTER if root.find(q(n)) is not None), None)
    el = etree.Element(q("trackRevisions"))
    anchor.addprevious(el) if anchor is not None else root.append(el)
tree.write("unpacked/word/settings.xml", xml_declaration=True, encoding="UTF-8", standalone=True)
```

Validate with `--original` so errors already present in the source document
are not counted as yours.

## Comments

Resolve every anchor before placing any marker, and fail if two anchors land
in the same block: stacked comment bubbles on one passage are hard for the
reviewer to read. Afterwards, verify the whole set of markers against the
expected ids. One `find()` per container sees at most one marker per
paragraph, so it reports a collision as a missing comment.

```python
from collections import Counter
paras = list(root.iter(q("p")))            # root = document.xml root
text = lambda p: "".join(t.text or "" for t in p.iter(q("t")))
loc = {}
for cid, needle in anchors.items():        # {comment_id: search_text}
    hits = [i for i, p in enumerate(paras) if needle in text(p)]
    assert len(hits) == 1, f"comment {cid}: {len(hits)} matches for {needle!r}"
    loc[cid] = hits[0]
dupes = {i: [c for c in loc if loc[c] == i] for i, n in Counter(loc.values()).items() if n > 1}
assert not dupes, f"anchors collide: {dupes}"   # pick more specific text, or merge

# after placing markers:
found = [m.get(q("id")) for m in root.iter(q("commentRangeStart"))]
expected = {str(c) for c in anchors}
assert set(found) == expected and len(found) == len(expected), (
    expected - set(found), set(found) - expected)
```

## Before you deliver

- Did every split carry its `<w:br/>`/`<w:tab/>`/field children across?
- Does `pandoc --track-changes=reject` diff clean against the original?
- Does `--track-changes=accept` show your edits and nothing else?
- Does the package check show no removed parts, no dropped structural
  counts, and only the changed parts you can explain?
- If the recipient should keep tracking: is `<w:trackRevisions/>` present,
  and does validation against `--original` pass?
- Were all comment anchors resolved to distinct blocks before placing?
- Was the marker check a whole-set comparison, not one row per container?

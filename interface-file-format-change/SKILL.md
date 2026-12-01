---
name: interface-file-format-change
description: >
  Plan and roll out a change to the format of a file another system reads: a
  separator, date or number format, column order, encoding, header or line
  ending in a bank file, ERP or SAP interface file, export, feed or CSV drop.
  Use when someone asks to "change the date format in the file", "use ~
  instead of |", "the other team needs DD-MM-YYYY", "add/remove a column", or
  sends a sample as "the agreed format", and before converting files already
  waiting in a drop folder.
---

# Interface file format change

Internal skill. The methodology is client-agnostic.

A file another system reads is a contract. The receiving side can't tell you
which bytes it parses until it fails, and files already written sit in the
drop folder in the old format. The recipe below makes the code deploy change
nothing, the switch a single data change, and the undo another one.

## 1. Pin down the target from bytes, not from a viewer

- Read the requester's reference sample as raw bytes
  (`xxd -l 400 sample.txt` or `head -c 400 sample.txt | od -c`).
  Spreadsheet tools show dates and numbers in the viewer's locale: a sample
  "confirmed by the business" once held `2026-11-18` in its bytes while the
  requester read `18-11-2026` on screen. If the bytes and the ask disagree,
  ask which one they mean before writing code.
- Write the target down per field: which columns, the exact pattern
  (`DD-MM-YYYY`, zero-padded or not), the separator, the encoding, BOM or no
  BOM, CRLF or LF, and quoting. Get it confirmed in writing.

## 2. Find every place the format is produced

- Find the single render path (the function that turns a value into text)
  and every caller. Search for the old pattern too: `isoformat`, `strftime`,
  `FORMAT(`, `CONVERT(`, the literal separator.
- List every output that shares that formatter, such as a mail copy, an Excel
  attachment, an archive, or a second consumer. Decide for each one whether
  it changes. A shared formatter changes all of them unless you decide
  otherwise.

## 3. Put the new format behind a setting whose default is the old bytes

- Add a setting (config row, env var, table value) read by the render path.
  When it is absent, the code produces today's output byte for byte.
- Prove it with a golden test: render a fixed input with the setting absent
  and compare the SHA-256 against a file produced by the current code
  (`shasum -a 256 golden.txt`). Add a second test with the setting on that
  checks the new pattern field by field.
- Deploying the code is then a no-op you can prove. Switching on is one data
  change; switching off (the undo) is deleting it. Neither needs a redeploy.

## 4. Convert files already waiting, in two passes

Files written before the switch and not yet picked up are still in the old
format. Convert them with a script that:

1. **Checks everything first, in memory:** parse every file, confirm the
   field count on every line, and confirm each target field matches the old
   pattern. On any surprise (unexpected value, odd field count, a file
   already in the new format), stop before writing anything.
2. **Backs up** the originals to a dated folder outside the drop folder.
3. **Rewrites** each file under the same name, then re-reads it: same line
   count, same field count, and only the intended fields differ from the
   backup.

Run it as a dry run first and show the counts. Time the switch and the
conversion so nothing new is written between them, or convert after the
switch and check the newest file's timestamp.

## 5. Verify after the switch

- The first new file: field counts, target fields in the new pattern, other
  fields unchanged against a file from before the switch.
- Each secondary output from step 2 behaves as decided.
- Tell the receiving team the time of the switch and the first file name in
  the new format, and give them the undo (delete the setting).

## Before you hand over

Re-read steps 1-5 and check: target confirmed from raw bytes, every output
sharing the formatter listed and decided, golden hash test passes with the
setting absent, waiting files converted with backups and a re-read, undo
written down.

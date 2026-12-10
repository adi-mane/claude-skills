#!/usr/bin/env python3
"""Check every */SKILL.md: frontmatter present, name matches its folder,
a description of 1-1024 characters, and every references/... path it (or
its reference files) mentions exists. Exits 1 on any problem."""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
problems = []


def frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None
    fields, key = {}, None
    for line in m.group(1).split("\n"):
        kv = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if kv:
            key, val = kv.group(1), kv.group(2).strip()
            fields[key] = "" if val in (">", "|", ">-", "|-") else val
        elif key and line.startswith((" ", "\t")):
            fields[key] = (fields[key] + " " + line.strip()).strip()
    return fields


skills = sorted(root.glob("*/SKILL.md"))
if not skills:
    problems.append("no */SKILL.md files found")
for skill in skills:
    folder = skill.parent
    fm = frontmatter(skill.read_text(encoding="utf-8"))
    if fm is None:
        problems.append(f"{skill}: no YAML frontmatter")
        continue
    if fm.get("name") != folder.name:
        problems.append(f"{skill}: name {fm.get('name')!r} does not match folder {folder.name!r}")
    desc = fm.get("description", "")
    if not 1 <= len(desc) <= 1024:
        problems.append(f"{skill}: description is {len(desc)} characters (want 1-1024)")
    for doc in [skill, *folder.glob("references/*.md")]:
        for ref in set(re.findall(r"(?<![\w/.-])references/[\w.-]+\.\w+", doc.read_text(encoding="utf-8"))):
            if not (folder / ref).exists():
                problems.append(f"{doc}: mentions {ref}, which does not exist")

for p in problems:
    print(f"::error::{p}")
print(f"checked {len(skills)} skills, {len(problems)} problem(s)")
sys.exit(1 if problems else 0)

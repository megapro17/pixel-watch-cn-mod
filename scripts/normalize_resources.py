#!/usr/bin/env python3
"""AAPT2 rejects resource entry names containing '$' (legacy AVD intermediate drawables).
Rename those resources and all their XML references consistently. Resource IDs are kept
through public.xml, so compiled code using R.* integer IDs is unaffected.
"""
from pathlib import Path
import re
import sys

ROOTS = [
    Path(__file__).resolve().parents[1] / "work" / "wearos",
    Path(__file__).resolve().parents[1] / "work" / "watch",
]

for root in ROOTS:
    res = root / "res"
    # Discover all resource names containing '$' from files and public.xml entries.
    names = set()
    for p in res.rglob("*"):
        if p.is_file() and "$" in p.name:
            names.add(p.stem if p.suffix else p.name)
    public = res / "values" / "public.xml"
    if public.exists():
        txt = public.read_text(encoding="utf-8")
        for m in re.finditer(r'<public\s+type="[^"]+"\s+name="([^"]*\$[^"]*)"', txt):
            names.add(m.group(1))
    # Longest names first to avoid prefix collisions (e.g. foo__0 and foo__0__1).
    names = sorted(names, key=len, reverse=True)
    mapping = {n: n.replace("$", "_pwcn_") for n in names}
    if not mapping:
        print(f"{root}: no $-resources")
        continue
    # Rename files
    for p in sorted(res.rglob("*"), key=lambda x: -len(x.name)):
        if p.is_file() and "$" in p.name:
            new_name = p.name.replace("$", "_pwcn_")
            p.rename(p.with_name(new_name))
    # Replace references in XML text
    changed = 0
    for p in res.rglob("*.xml"):
        if not p.is_file():
            continue
        txt = p.read_text(encoding="utf-8")
        orig = txt
        for old, new in mapping.items():
            txt = txt.replace(old, new)
        if txt != orig:
            p.write_text(txt, encoding="utf-8")
            changed += 1
    print(f"{root}: renamed {len(mapping)} resource names, updated {changed} XML files")

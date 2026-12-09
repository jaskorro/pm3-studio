"""Collect user-visible Russian strings (development helper)."""
from __future__ import annotations

import collections
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
pattern = re.compile(r"""["']([^"'\n]*[А-Яа-яЁё][^"'\n]*)["']""")
strings: collections.Counter = collections.Counter()
files: dict[str, set[str]] = {}
for path in list((root / "pm3gui").rglob("*.py")) + [root / "app.py"]:
    for match in pattern.finditer(path.read_text(encoding="utf-8")):
        text = match.group(1)
        if len(text) < 2:
            continue
        strings[text] += 1
        files.setdefault(text, set()).add(path.name)

print("unique:", len(strings), "total:", sum(strings.values()))
limit = int(sys.argv[1]) if len(sys.argv) > 1 else 400
for text, count in strings.most_common(limit):
    where = ",".join(sorted(files[text])[:2])
    print(f"{count:3d} | {where:18s} | {text}")

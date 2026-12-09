"""Dump user-visible Russian strings as JSON, grouped by source file."""
from __future__ import annotations

import json
import re
from pathlib import Path

root = Path(__file__).resolve().parent.parent
pattern = re.compile(r"""["']([^"'\n]*[А-Яа-яЁё][^"'\n]*)["']""")
out: dict[str, list[str]] = {}
for path in sorted(list((root / "pm3gui").rglob("*.py")) + [root / "app.py"]):
    if path.name in ("i18n.py",):
        continue
    rel = str(path.relative_to(root)).replace("\\", "/")
    seen: list[str] = []
    for match in pattern.finditer(path.read_text(encoding="utf-8")):
        text = match.group(1)
        if len(text) >= 2 and text not in seen:
            seen.append(text)
    if seen:
        out[rel] = seen

target = root / "tools" / "strings_ru.json"
target.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("files:", len(out), "strings:", sum(len(v) for v in out.values()), "->", target)

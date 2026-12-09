"""Extract runtime string constants (AST) that contain Cyrillic.

Unlike a regex scan this merges adjacent literals ("a" "b" -> "ab") and therefore
matches the strings the UI actually displays.
"""
from __future__ import annotations

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CYR = set("абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ")


def has_cyr(text: str) -> bool:
    return any(ch in CYR for ch in text)


found: dict[str, str] = {}
for path in sorted(list((ROOT / "pm3gui").rglob("*.py")) + [ROOT / "app.py"]):
    if path.name == "i18n.py":
        continue
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError:
        continue
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value
            if len(text) >= 2 and has_cyr(text) and text not in found:
                found[text] = str(path.relative_to(ROOT)).replace("\\", "/")

target = ROOT / "tools" / "strings_ast.json"
target.write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
print("runtime strings:", len(found), "->", target)

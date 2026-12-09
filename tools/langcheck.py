"""Check the interface for untranslated Russian text in English mode.

Walks every page, applies the translation sweep and reports visible widget
strings, tree rows and text areas that still contain Cyrillic characters.

Usage::

    python tools/langcheck.py
"""
from __future__ import annotations

import os
import re
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["PM3GUI_NO_AUTOCONNECT"] = "1"

from pm3gui import i18n  # noqa: E402
from pm3gui.ui.mainwindow import MainWindow  # noqa: E402

CYRILLIC = re.compile(r"[А-Яа-яЁё]")
TEXT_WIDGETS = (
    tk.Label,
    tk.Button,
    tk.Checkbutton,
    tk.Radiobutton,
    tk.Message,
    ttk.Label,
    ttk.Button,
    ttk.Checkbutton,
    ttk.Radiobutton,
)


def visible(widget) -> bool:
    try:
        return bool(widget.winfo_manager()) or isinstance(widget, (tk.Tk, tk.Toplevel))
    except tk.TclError:
        return False


def collect(widget, out: list[tuple[str, str, str]]) -> None:
    try:
        cls = widget.winfo_class()
        name = widget.winfo_name()
    except tk.TclError:
        return
    if isinstance(widget, TEXT_WIDGETS):
        try:
            text = str(widget.cget("text"))
        except tk.TclError:
            text = ""
        if CYRILLIC.search(text):
            out.append((cls, name, text.replace("\n", "\\n")[:160]))
    if isinstance(widget, ttk.Combobox):
        for value in widget.cget("values"):
            value = str(value)
            if CYRILLIC.search(value) and value != "Русский":
                out.append((cls, name, "value: " + value.replace("\n", "\\n")[:160]))
    if isinstance(widget, ttk.Treeview):
        try:
            for iid in widget.get_children():
                _collect_tree(widget, iid, out)
        except tk.TclError:
            pass
    if isinstance(widget, tk.Text):
        try:
            text = widget.get("1.0", "end-1c").strip()
        except tk.TclError:
            text = ""
        if CYRILLIC.search(text):
            out.append((cls, name, "text: " + text.replace("\n", "\\n")[:160]))
    for child in widget.winfo_children():
        collect(child, out)


def _collect_tree(tree: ttk.Treeview, iid: str, out: list[tuple[str, str, str]]) -> None:
    try:
        text = str(tree.item(iid, "text"))
        values = [str(v) for v in tree.item(iid, "values")]
    except tk.TclError:
        return
    if CYRILLIC.search(text):
        out.append(("TreeviewItem", tree.winfo_name(), text[:160]))
    for value in values:
        if CYRILLIC.search(value):
            out.append(("TreeviewCell", tree.winfo_name(), value[:160]))
    for child in tree.get_children(iid):
        _collect_tree(tree, child, out)


def main() -> int:
    root = tk.Tk()
    root.geometry("1400x900+30+30")
    window = MainWindow(root)
    window.settings.language = "en"
    window.apply_language()
    found: dict[tuple[str, str, str], list[str]] = {}
    for key in window.pages:
        window.show_page(key)
        for _ in range(5):
            root.update()
            time.sleep(0.01)
        i18n.sweep(root)
        out: list[tuple[str, str, str]] = []
        collect(window.pages[key], out)
        for item in out:
            found.setdefault(item, []).append(key)
    window.show_page("dashboard")
    root.update()
    i18n.sweep(root)
    out = []
    collect(root, out)
    for item in out:
        found.setdefault(item, []).append("shell")
    print(f"untranslated strings: {len(found)}")
    for (cls, name, text), pages in sorted(found.items()):
        print(f"  [{','.join(sorted(set(pages)))}] {cls} {name}: {text}")
    window._closing = True
    try:
        window.session.shutdown()
    except Exception:
        pass
    root.destroy()
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())

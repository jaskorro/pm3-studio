"""Runtime Russian/English translation of the Tk widget tree.

The source code always writes Russian strings; when the interface language is
English every widget text is looked up in ``data/i18n_en.json`` and replaced.
Dynamic strings that embed numbers are handled by the regex rules below.

The translation is applied by sweeping the widget tree (``sweep``), so it works
for labels created both at build time and later from event handlers.
"""
from __future__ import annotations

import json
import re
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from .config import bundled_path

LANG = "en"

_EN: dict[str, str] = {}
_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^Файлов: (\d+)$"), r"Files: \1"),
    (re.compile(r"^Команд: (\d+)$"), r"Commands: \1"),
    (re.compile(r"^Измерений: (\d+) · максимум ([-\d.,]+) В$"),
     r"Measurements: \1 · max \2 V"),
    (re.compile(r"^Удалено файлов: (\d+)$"), r"Deleted files: \1"),
    (re.compile(r"^Дамп сохранён: (.+)$"), r"Dump saved: \1"),
    (re.compile(r"^Дамп сохранён$"), "Dump saved"),
    (re.compile(r"^Клиент сохранил: (.+)$"), r"Client saved: \1"),
    (re.compile(r"^Клиент не сохранил дамп: (.+)$"), r"Client did not save a dump: \1"),
    (re.compile(r"^Подключение к (.+)…$"), r"Connecting to \1…"),
    (re.compile(r"^(.+) · готово$"), r"\1 · ready"),
    (re.compile(r"^(.+) · выполняется$"), r"\1 · running"),
    (re.compile(r"^Ошибка страницы: (.+)$"), r"Page error: \1"),
    (re.compile(r"^Ошибка обработчика: (.+)$"), r"Handler error: \1"),
    (re.compile(r"^Скопировано: (.+)$"), r"Copied: \1"),
    (re.compile(r"^Отчёт сохранён: (.+)$"), r"Report saved: \1"),
    (re.compile(r"^Журнал сохранён: (.+)$"), r"Log saved: \1"),
    (re.compile(r"^Найдено образов: (\d+)$"), r"Images found: \1"),
    (re.compile(r"^Удалено файлов: (\d+)$"), r"Files deleted: \1"),
    (re.compile(r"^Найдено: (.+)$"), r"Found: \1"),
    (re.compile(r"^Шаг (\d+) из (\d+)$"), r"Step \1 of \2"),
    (re.compile(r"^Порт: (.+)$"), r"Port: \1"),
    (re.compile(r"^Прошивка… (\d+) с$"), r"Flashing… \1 s"),
    (re.compile(r"^Прошивка… (\d+) %$"), r"Flashing… \1 %"),
    (re.compile(r"^найдено образов: (\d+)$"), r"images found: \1"),
    (re.compile(r"^(\d+) из (\d+)$"), r"\1 of \2"),
    (re.compile(r"^Читать (.+)$"), r"Read \1"),
    (re.compile(r"^Чтение меток (.+)\.$"), r"Read \1 tags."),
    (re.compile(r"^Информация (.+)$"), r"\1 information"),
    (re.compile(r"^Настройка антенны (.+)$"), r"\1 antenna tuning"),
    (re.compile(r"^Приглашения: вкл$"), "Prompts: on"),
    (re.compile(r"^Приглашения: выкл$"), "Prompts: off"),
    (re.compile(r"^Дамп (\d+) B$"), r"Dump \1 B"),
    (re.compile(r"^([\d.,]+) Б$"), r"\1 B"),
    (re.compile(r"^([\d.,]+) КБ$"), r"\1 KB"),
    (re.compile(r"^([\d.,]+) МБ$"), r"\1 MB"),
    (re.compile(r"^([\d.,]+) ГБ$"), r"\1 GB"),
    (re.compile(r"^(.+) · сохранён$"), r"\1 · saved"),
    (re.compile(r"^(.+) \(офлайн\)$"), r"\1 (offline)"),
    (re.compile(r"^(.+) · вкл$"), r"\1 · on"),
    (re.compile(r"^(.+) · выкл$"), r"\1 · off"),
    (re.compile(r"^● выполняется команда$"), "● command running"),
    (re.compile(r"^● подключение…$"), "● connecting…"),
    (re.compile(r"^● ошибка$"), "● error"),
    (re.compile(r"^● не подключено$"), "● not connected"),
    (re.compile(r"^● офлайн · готово$"), "● offline · ready"),
    (re.compile(r"^Ошибка: (.+)$"), r"Error: \1"),
    (re.compile(r"^Запуск: (.+)$"), r"Launch: \1"),
    (re.compile(r"^Запуск (.+) · офлайн$"), r"Starting \1 · offline"),
    (re.compile(r"^Запуск (.+) · (.+)$"), r"Starting \1 · \2"),
    (re.compile(r"^Сканирование: (.+)$"), r"Scanning: \1"),
    (re.compile(r"^Сохранение трассы: (.+)$"), r"Saving trace: \1"),
    (re.compile(r"^Сохранение сэмплов: (.+)$"), r"Saving samples: \1"),
    (re.compile(r"^Прошивальщик завершился с кодом (\d+)\.$"),
     r"The flasher exited with code \1."),
    (re.compile(r"^Справка для «(.+)» не найдена$"), r'No help found for "\1"'),
]


def load() -> None:
    """Read the English catalogue (missing file simply means no translation)."""
    global _EN
    try:
        path = bundled_path("data", "i18n_en.json")
        _EN = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        _EN = {}


def catalogue_size() -> int:
    return len(_EN)


def set_language(code: str) -> None:
    global LANG
    LANG = "en" if str(code or "").lower().startswith("en") else "ru"


def tr(text: str) -> str:
    """Translate one string; unknown strings are returned unchanged."""
    if LANG == "ru" or not text:
        return text
    hit = _EN.get(text)
    if hit is not None:
        return hit
    if text.startswith("  ·  "):
        # section hint appended to a heading by the page builder
        base = tr(text[5:])
        if base != text[5:]:
            return "  ·  " + base
    if text.endswith(" *") and len(text) > 2:
        # required-field marker appended by the form builder
        base = tr(text[:-2])
        if base != text[:-2]:
            return base + " *"
    if text.isupper():
        # labels are often written in lower case and uppercased by the widget
        base = _EN.get(text.lower().capitalize())
        if base:
            return base.upper()
    for pattern, repl in _RULES:
        if pattern.match(text):
            return pattern.sub(repl, text)
    return text


# ---------------------------------------------------------------- sweep
_TEXT_WIDGETS = (
    tk.Label,
    tk.Button,
    tk.Checkbutton,
    tk.Radiobutton,
    tk.Menubutton,
    tk.Message,
    ttk.Label,
    ttk.Button,
    ttk.Checkbutton,
    ttk.Radiobutton,
)


def _apply(widget, current: str) -> None:
    source = getattr(widget, "_i18n_ru", None)
    if source is None or (current != source and current != tr(source)):
        # the code wrote a new (Russian) string
        source = current
        widget._i18n_ru = source
    target = tr(source)
    if current != target:
        try:
            widget.configure(text=target)
        except tk.TclError:
            pass


def _sweep_tree(widget) -> None:
    for child in widget.winfo_children():
        try:
            if isinstance(child, _TEXT_WIDGETS):
                _apply(child, child.cget("text"))
            elif isinstance(child, ttk.Treeview):
                _apply_treeview(child)
            elif isinstance(child, (tk.Toplevel, tk.Tk)):
                _apply_title(child)
        except Exception:
            pass
        _sweep_tree(child)


def _apply_treeview(tree: ttk.Treeview) -> None:
    cols = ["#0", *tree["columns"]]
    stored = getattr(tree, "_i18n_ru_cols", None)
    if stored is None:
        stored = {}
        tree._i18n_ru_cols = stored
    for col in cols:
        try:
            current = str(tree.heading(col, "text"))
        except tk.TclError:
            continue
        source = stored.get(col, current)
        if current != source and current != tr(source):
            source = current
        stored[col] = source
        target = tr(source)
        if current != target:
            try:
                tree.heading(col, text=target)
            except tk.TclError:
                pass


def _apply_title(window) -> None:
    try:
        current = window.title()
    except tk.TclError:
        return
    source = getattr(window, "_i18n_ru_title", None)
    if source is None or (current != source and current != tr(source)):
        source = current
        window._i18n_ru_title = source
    target = tr(source)
    if current != target:
        try:
            window.title(target)
        except tk.TclError:
            pass


def sweep(root) -> None:
    """Translate every visible widget below ``root`` (cheap enough for a timer)."""
    if LANG == "ru":
        return
    try:
        if isinstance(root, (tk.Tk, tk.Toplevel)):
            _apply_title(root)
        _sweep_tree(root)
    except Exception:
        pass


def retranslate(root) -> None:
    """Re-apply all texts after the language changed (both directions)."""
    if LANG == "en":
        sweep(root)
        return
    try:
        if isinstance(root, (tk.Tk, tk.Toplevel)):
            _restore_title(root)
        _restore_widgets(root)
    except Exception:
        pass


def _restore_widgets(widget) -> None:
    for child in widget.winfo_children():
        try:
            if isinstance(child, _TEXT_WIDGETS):
                source = getattr(child, "_i18n_ru", None)
                if source is not None and child.cget("text") != source:
                    child.configure(text=source)
            elif isinstance(child, ttk.Treeview):
                stored = getattr(child, "_i18n_ru_cols", {})
                for col, text in stored.items():
                    try:
                        child.heading(col, text=text)
                    except tk.TclError:
                        pass
            elif isinstance(child, (tk.Toplevel, tk.Tk)):
                _restore_title(child)
        except Exception:
            pass
        _restore_widgets(child)


def _restore_title(window) -> None:
    source = getattr(window, "_i18n_ru_title", None)
    if source:
        try:
            window.title(source)
        except tk.TclError:
            pass

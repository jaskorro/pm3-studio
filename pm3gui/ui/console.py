"""Console/log widgets with Proxmark3-aware colouring."""
from __future__ import annotations

import re
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk
from typing import Callable

from .. import i18n
from ..catalog import strip_ansi
from . import theme
from .widgets import Button

PROMPT_RE = re.compile(r"^\s*\[(?:usb|offline|bt)[^\]]*\]\s*pm3\s*-->")

TAGS = {
    "default": theme.TEXT,
    "prompt": theme.ACCENT,
    "plus": theme.GREEN,
    "equals": theme.BLUE,
    "info": "#9fd0ff",
    "warn": theme.YELLOW,
    "error": theme.RED,
    "muted": theme.MUTED,
    "header": "#ffd7b0",
    "system": theme.PURPLE,
}


def line_tag(line: str) -> str:
    s = line.lstrip()
    if PROMPT_RE.match(line):
        return "prompt"
    if s.startswith("[!!]") or s.startswith("[-]") or s.lower().startswith("error"):
        return "error"
    if s.startswith("[!]") or s.startswith("[?]"):
        return "warn"
    if s.startswith("[+]"):
        return "plus"
    if s.startswith("[=]"):
        return "equals"
    if s.startswith("[#]"):
        return "info"
    if s.startswith("[") and s.endswith("]") and len(s) < 40:
        return "header"
    if s.startswith("·"):
        return "system"
    return "default"


class LogView(tk.Frame):
    def __init__(
        self,
        parent: tk.Misc,
        show_prompts: bool = True,
        height: int = 14,
        horizontal: bool = True,
        font_key: str = "mono",
        max_lines: int = 20000,
    ) -> None:
        super().__init__(parent, bg=theme.CONSOLE_BG, highlightbackground=theme.BORDER, highlightthickness=1)
        self.show_prompts = show_prompts
        self.max_lines = max_lines
        self.text = tk.Text(
            self,
            bg=theme.CONSOLE_BG,
            fg=theme.TEXT,
            insertbackground=theme.ACCENT,
            selectbackground=theme.ACCENT_DARK,
            selectforeground="#ffffff",
            font=theme.FONTS[font_key],
            relief="flat",
            bd=0,
            padx=12,
            pady=10,
            wrap="none",
            height=height,
            state="disabled",
            cursor="arrow",
        )
        vsb = ttk.Scrollbar(
            self, orient="vertical", command=self.text.yview, style="Dark.Vertical.TScrollbar"
        )
        self.text.configure(yscrollcommand=vsb.set)
        self.text.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        self.hsb = None
        if horizontal:
            self.hsb = ttk.Scrollbar(
                self, orient="horizontal", command=self.text.xview, style="Dark.Horizontal.TScrollbar"
            )
            self.text.configure(xscrollcommand=self.hsb.set)
            self.hsb.grid(row=1, column=0, sticky="ew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        for name, color in TAGS.items():
            self.text.tag_configure(name, foreground=color)
        self.text.tag_configure("bold", font=theme.FONTS["mono_bold"])
        self.text.bind("<Control-c>", self._copy)
        self.text.bind("<Button-3>", self._menu)
        self._menu_widget = tk.Menu(self, tearoff=0, bg=theme.SURFACE2, fg=theme.TEXT,
                                    activebackground=theme.ACCENT_DARK, activeforeground="#ffffff",
                                    font=theme.FONTS["small"], bd=0)
        self._menu_widget.add_command(label="Копировать", command=self._copy)
        self._menu_widget.add_command(label="Выделить всё", command=self._select_all)

    # ------------------------------------------------------------------ write
    def _at_bottom(self) -> bool:
        try:
            return self.text.yview()[1] > 0.995
        except tk.TclError:
            return True

    def append_line(self, line: str) -> None:
        line = strip_ansi(line)
        if not self.show_prompts and PROMPT_RE.match(line):
            return
        follow = self._at_bottom()
        self.text.configure(state="normal")
        tag = line_tag(line)
        self.text.insert("end", line + "\n", tag)
        if self.text.index("end-1c").split(".")[0] and int(self.text.index("end-1c").split(".")[0]) > self.max_lines:
            self.text.delete("1.0", f"{max(1, self.max_lines // 5)}.0")
        self.text.configure(state="disabled")
        if follow:
            self.text.see("end")

    def append_system(self, text: str) -> None:
        for line in text.splitlines() or [""]:
            self.append_line("· " + i18n.tr(line))

    def append_text(self, text: str) -> None:
        for line in text.splitlines():
            self.append_line(line)

    def clear(self) -> None:
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")

    def get_text(self) -> str:
        return self.text.get("1.0", "end-1c")

    def save(self, path: str) -> bool:
        try:
            Path(path).write_text(self.get_text(), encoding="utf-8")
            return True
        except Exception:
            return False

    def _copy(self, _event=None) -> str:
        try:
            sel = self.text.get("sel.first", "sel.last")
            self.clipboard_clear()
            self.clipboard_append(sel)
        except tk.TclError:
            pass
        return "break"

    def _select_all(self) -> None:
        self.text.tag_add("sel", "1.0", "end-1c")

    def _menu(self, event) -> None:
        try:
            self._menu_widget.tk_popup(event.x_root, event.y_root)
        finally:
            self._menu_widget.grab_release()


class ConsoleView(tk.Frame):
    def __init__(
        self,
        parent: tk.Misc,
        on_send: Callable[[str], bool],
        command_provider: Callable[[str], list[str]] | None = None,
        history_file: str | Path | None = None,
        show_prompts: bool = True,
    ) -> None:
        super().__init__(parent, bg=theme.BG)
        self.on_send = on_send
        self.command_provider = command_provider
        self.history_file = Path(history_file) if history_file else None
        self.history: list[str] = []
        self._hist_index = 0
        self._load_history()

        toolbar = tk.Frame(self, bg=theme.BG)
        toolbar.pack(fill="x", pady=(0, 8))
        tk.Label(
            toolbar,
            text="Консоль Proxmark3",
            bg=theme.BG,
            fg=theme.TEXT,
            font=theme.FONTS["h1"],
        ).pack(side="left")
        self.status = tk.Label(
            toolbar, text="● Не подключено", bg=theme.BG, fg=theme.MUTED, font=theme.FONTS["small"]
        )
        self.status.pack(side="left", padx=(14, 0))
        Button(toolbar, "Очистить", command=self.clear, kind="ghost", small=True).pack(side="right", padx=(6, 0))
        Button(toolbar, "Сохранить журнал", command=self._save, kind="ghost", small=True).pack(side="right")

        self.log = LogView(self, show_prompts=show_prompts, height=20)
        self.log.pack(fill="both", expand=True)

        bottom = tk.Frame(self, bg=theme.BG)
        bottom.pack(fill="x", pady=(10, 0))
        prompt = tk.Label(
            bottom, text="pm3 ›", bg=theme.BG, fg=theme.ACCENT, font=theme.FONTS["mono_bold"]
        )
        prompt.pack(side="left", padx=(2, 8))
        self.var = tk.StringVar()
        self.entry = ttk.Entry(bottom, textvariable=self.var, style="Dark.TEntry", font=theme.FONTS["mono"])
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", self._submit)
        self.entry.bind("<Up>", self._history_up)
        self.entry.bind("<Down>", self._history_down)
        self.entry.bind("<Tab>", self._complete)
        self.entry.bind("<Control-l>", lambda e: self.clear())
        self.send_btn = Button(bottom, "Отправить", command=self._submit, kind="primary")
        self.send_btn.pack(side="left", padx=(8, 0))
        self.stop_btn = Button(bottom, "Стоп (Enter)", command=self._stop, kind="danger")
        self.stop_btn.pack(side="left", padx=(6, 0))
        self.stop_btn.set_enabled(False)

        hint = tk.Label(
            self,
            text="Enter — отправить · ↑/↓ — история · Tab — автодополнение · Ctrl+L — очистить",
            bg=theme.BG,
            fg=theme.MUTED2,
            font=theme.FONTS["tiny"],
            anchor="w",
        )
        hint.pack(fill="x", pady=(6, 0))
        self.entry.focus_set()

    # ------------------------------------------------------------------ state
    def set_status(self, text: str, color: str = theme.MUTED, busy: bool = False) -> None:
        self.status.configure(text=text, fg=color)
        self.stop_btn.set_enabled(busy)

    def insert(self, text: str, replace: bool = False) -> None:
        if replace:
            self.var.set(text)
        else:
            current = self.var.get()
            self.var.set((current + " " + text).strip())
        self.entry.icursor("end")
        self.entry.focus_set()

    def focus_input(self) -> None:
        self.entry.focus_set()
        self.entry.selection_range(0, "end")

    def clear(self) -> None:
        self.log.clear()

    def _save(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self,
            title=i18n.tr("Сохранить журнал"),
            defaultextension=".log",
            filetypes=[
                (i18n.tr("Журнал"), "*.log *.txt"),
                (i18n.tr("Все файлы"), "*.*"),
            ],
        )
        if not path:
            return
        if self.log.save(path):
            self.log.append_system(f"Журнал сохранён: {path}")
        else:
            self.log.append_system("Не удалось сохранить журнал")

    # ------------------------------------------------------------------ input
    def _submit(self, _event=None) -> str:
        cmd = self.var.get().strip()
        if not cmd:
            return "break"
        if not self.on_send(cmd):
            return "break"
        self._add_history(cmd)
        self.var.set("")
        return "break"

    def _stop(self) -> None:
        if hasattr(self, "_stop_cb") and self._stop_cb:
            self._stop_cb()

    def set_stop_callback(self, cb: Callable[[], None]) -> None:
        self._stop_cb = cb

    def _add_history(self, cmd: str) -> None:
        if not self.history or self.history[-1] != cmd:
            self.history.append(cmd)
            self.history = self.history[-300:]
            self._hist_index = len(self.history)
            self._save_history()

    def _history_up(self, _event=None) -> str:
        if not self.history:
            return "break"
        self._hist_index = max(0, self._hist_index - 1)
        self.var.set(self.history[self._hist_index])
        self.entry.icursor("end")
        return "break"

    def _history_down(self, _event=None) -> str:
        if not self.history:
            return "break"
        self._hist_index = min(len(self.history), self._hist_index + 1)
        if self._hist_index >= len(self.history):
            self.var.set("")
        else:
            self.var.set(self.history[self._hist_index])
        self.entry.icursor("end")
        return "break"

    def _complete(self, _event=None) -> str:
        if not self.command_provider:
            return "break"
        text = self.var.get()
        matches = self.command_provider(text)
        if not matches:
            return "break"
        if len(matches) == 1:
            self.var.set(matches[0] + " ")
            self.entry.icursor("end")
            return "break"
        prefix = text
        while prefix:
            candidates = [m for m in matches if m.startswith(prefix)]
            if len(candidates) <= 1:
                break
            prefix = prefix[:-1]
        if prefix and prefix != text:
            self.var.set(prefix)
            self.entry.icursor("end")
        return "break"

    def _load_history(self) -> None:
        if not self.history_file:
            return
        try:
            lines = self.history_file.read_text(encoding="utf-8").splitlines()
            self.history = [ln for ln in lines if ln.strip()][-300:]
            self._hist_index = len(self.history)
        except Exception:
            self.history = []

    def _save_history(self) -> None:
        if not self.history_file:
            return
        try:
            self.history_file.write_text("\n".join(self.history), encoding="utf-8")
        except Exception:
            pass

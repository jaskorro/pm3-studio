"""Strip with the last successful tag read and a "save dump" action."""
from __future__ import annotations

import tkinter as tk

from .. import i18n
from .. import reader
from . import theme
from .widgets import Button


class DumpBar(tk.Frame):
    """Shows the latest read result and lets the user store it as a dump."""

    def __init__(self, parent: tk.Misc, app) -> None:
        super().__init__(
            parent,
            bg=theme.SURFACE2,
            highlightbackground=theme.BORDER,
            highlightthickness=1,
        )
        self.app = app

        tk.Label(
            self,
            text="ДАМП",
            bg=theme.SURFACE2,
            fg=theme.MUTED2,
            font=theme.FONTS["tiny"],
        ).pack(side="left", padx=(12, 8), pady=7)

        self.label = tk.Label(
            self,
            text="пока нет успешного чтения",
            bg=theme.SURFACE2,
            fg=theme.MUTED,
            font=theme.FONTS["small"],
            anchor="w",
        )
        self.label.pack(side="left", fill="x", expand=True)

        self.save_btn = Button(
            self,
            "Сохранить дамп",
            command=self.save,
            kind="primary",
            small=True,
            width=15,
            padx=10,
        )
        self.save_btn.pack(side="right", padx=(8, 10), pady=4)
        self.save_btn.set_enabled(False)
        Button(
            self,
            "Папка дампов",
            command=self.app.open_dump_dir,
            kind="ghost",
            small=True,
            padx=8,
        ).pack(side="right", pady=4)

        self.refresh()

    # ------------------------------------------------------------------ state
    def on_read(self, result: "reader.ReadResult | None") -> None:
        self._result = result
        self.refresh()

    def refresh(self) -> None:
        result = getattr(self, "_result", None) or self.app.last_read
        if result is None:
            self.label.configure(text="пока нет успешного чтения", fg=theme.MUTED)
            self.save_btn.set_enabled(False)
            return
        when = result.when
        import time as _time

        stamp = _time.strftime("%H:%M:%S", _time.localtime(when))
        saved = " · " + i18n.tr("сохранён автоматически") if result.dump_files else ""
        self.label.configure(
            text=f"{result.band} · {result.title} · {stamp}{saved}",
            fg=theme.TEXT,
        )
        self.save_btn.set_enabled(True)

    # ----------------------------------------------------------------- action
    def save(self) -> None:
        result = getattr(self, "_result", None) or self.app.last_read
        if result is None:
            self.app.notify("Сначала прочитайте метку", error=True)
            return
        path = self.app.save_last_dump(force=True)
        if path is not None:
            self.refresh()

"""Persistent bottom console pane, visible on every page."""
from __future__ import annotations

import tkinter as tk

from .. import i18n
from ..catalog import strip_ansi
from . import theme
from .console import LogView
from .widgets import Button, Dot


class LogDock(tk.Frame):
    """Always-on transcript shared by all pages.

    Collapsed it still shows the newest line, so the live journal never
    disappears; expanded it behaves like the console log.
    """

    def __init__(self, parent: tk.Misc, app, open_state: bool = True) -> None:
        super().__init__(
            parent,
            bg=theme.SURFACE,
            highlightbackground=theme.BORDER,
            highlightthickness=1,
        )
        self.app = app
        self._open = bool(open_state)
        self._last = ""

        head = tk.Frame(self, bg=theme.SURFACE)
        head.pack(fill="x", padx=10, pady=(6, 0))
        self.dot = Dot(head, theme.MUTED2, 8)
        self.dot.pack(side="left", padx=(0, 8))
        self.title = tk.Label(
            head,
            text="Живой журнал",
            bg=theme.SURFACE,
            fg=theme.TEXT,
            font=theme.FONTS["small_bold"] if "small_bold" in theme.FONTS else theme.FONTS["small"],
            anchor="w",
        )
        self.title.pack(side="left")
        self.status = tk.Label(
            head,
            text="не подключено",
            bg=theme.SURFACE,
            fg=theme.MUTED2,
            font=theme.FONTS["tiny"],
            anchor="w",
        )
        self.status.pack(side="left", padx=(10, 0))

        self.toggle_btn = Button(
            head,
            "Свернуть ▾",
            command=self.toggle,
            kind="ghost",
            small=True,
        )
        self.toggle_btn.pack(side="right")
        Button(head, "Очистить", command=self.clear, kind="ghost", small=True).pack(
            side="right", padx=(0, 6)
        )
        Button(
            head,
            "В консоль",
            command=self._open_console,
            kind="ghost",
            small=True,
        ).pack(side="right", padx=(0, 6))

        self.last_line = tk.Label(
            self,
            text="",
            bg=theme.SURFACE,
            fg=theme.MUTED,
            font=theme.FONTS["mono_small"],
            anchor="w",
            justify="left",
        )

        self.body = tk.Frame(self, bg=theme.SURFACE)
        self.log = LogView(self.body, height=6, horizontal=True, max_lines=8000)
        self.log.pack(fill="both", expand=True)

        self._apply_state()
        self.set_status(app.session.state, app.session.status_text())

    # ------------------------------------------------------------------ state
    def _apply_state(self) -> None:
        if self._open:
            self.last_line.pack_forget()
            # re-pack the body after the header
            self.body.pack(fill="both", expand=True, padx=10, pady=(6, 10))
            self.toggle_btn.set_text("Свернуть ▾")
        else:
            self.body.pack_forget()
            self.last_line.pack(fill="x", padx=12, pady=(2, 7))
            self.toggle_btn.set_text("Развернуть ▴")

    def toggle(self) -> None:
        self._open = not self._open
        self._apply_state()
        try:
            self.app.settings.log_dock_open = self._open
            self.app.settings.save()
        except Exception:
            pass

    @property
    def is_open(self) -> bool:
        return self._open

    def set_open(self, value: bool) -> None:
        if value != self._open:
            self.toggle()

    def set_status(self, state: str, text: str = "") -> None:
        colors = {
            "idle": theme.MUTED2,
            "starting": theme.YELLOW,
            "ready": theme.GREEN,
            "busy": theme.YELLOW,
            "error": theme.RED,
        }
        color = colors.get(state, theme.MUTED2)
        try:
            self.dot.set_color(color)
            self.status.configure(text=text or state, fg=color)
        except tk.TclError:
            pass

    # ----------------------------------------------------------------- output
    def append(self, line: str) -> None:
        self.log.append_line(line)
        clean = strip_ansi(line).strip()
        if clean:
            self._last = clean
            if not self._open:
                self.last_line.configure(text=clean[-160:])

    def append_system(self, text: str) -> None:
        text = i18n.tr(text)
        self.log.append_system(text)
        if not self._open:
            self.last_line.configure(text="· " + text.splitlines()[-1][:150])

    def clear(self) -> None:
        self.log.clear()
        self._last = ""
        self.last_line.configure(text="")

    def _open_console(self) -> None:
        self.app.show_page("console")

    # ----------------------------------------------------------------- events
    def on_event(self, kind: str, payload: tuple) -> None:
        if kind == "line":
            self.append(str(payload[0]))
        elif kind == "state":
            self.set_status(str(payload[0]), self.app.session.status_text())
        elif kind == "notice":
            self.append_system(str(payload[0]))
        elif kind == "error":
            self.append_system("Ошибка: " + str(payload[0]))
            self.set_status("error", "ошибка")
        elif kind == "exit":
            self.set_status("idle", "клиент завершился")
            self.append_system("Клиент завершился")

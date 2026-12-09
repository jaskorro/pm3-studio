"""Sniffing HQ/LF traffic and saving captures."""
from __future__ import annotations

import datetime as _dt
from pathlib import Path
import tkinter as tk

from .. import theme
from ..console import LogView
from ..widgets import Button, Card
from .base import Page


class SnifferPage(Page):
    key = "sniffer"
    title = "Сниффер"
    subtitle = "Захват обмена между считывателем и меткой"

    def build(self) -> None:
        self._active = False

        bar = tk.Frame(self, bg=theme.BG)
        bar.pack(fill="x", pady=(0, 12))
        self.buttons: list[Button] = []
        for label, cmd in (
            ("HF · 13.56", "hf sniff"),
            ("ISO 14443-A", "hf 14a sniff"),
            ("iCLASS", "hf iclass sniff"),
            ("LF · 125 кГц", "lf sniff"),
        ):
            btn = Button(bar, label, command=lambda c=cmd: self.start(c), kind="primary")
            btn.pack(side="left", padx=(0, 8))
            self.buttons.append(btn)
        self.stop_btn = Button(bar, "Стоп", command=self.stop, kind="danger")
        self.stop_btn.pack(side="left")
        self.stop_btn.set_enabled(False)
        self.status = tk.Label(
            bar, text="Готово к захвату", bg=theme.BG, fg=theme.MUTED, font=theme.FONTS["small"]
        )
        self.status.pack(side="right")

        info = tk.Label(
            self,
            text=(
                "Во время захвата поднесите метку к считывателю и выполните обычное действие. "
                "Остановите захват кнопкой «Стоп», затем сохраните трассу или сэмплы."
            ),
            bg=theme.BLUE_DARK,
            fg="#bcd9ff",
            font=theme.FONTS["small"],
            anchor="w",
            justify="left",
            wraplength=1060,
            padx=12,
            pady=8,
        )
        info.pack(fill="x", pady=(0, 10))

        logcard = Card(self, "Захваченные данные")
        logcard.pack(fill="both", expand=True, pady=(0, 12))
        self.log = LogView(logcard.body, height=14, horizontal=True)
        self.log.pack(fill="both", expand=True)
        Button(
            logcard.body, "Очистить", command=self.log.clear, kind="ghost", small=True
        ).pack(anchor="e", pady=(8, 0))

        actions = Card(self, "После захвата")
        actions.pack(fill="x")
        row = tk.Frame(actions.body, bg=theme.SURFACE)
        row.pack(fill="x")
        Button(
            row, "Сохранить трассу (.trace)", command=self.save_trace, kind="secondary"
        ).pack(side="left")
        Button(
            row, "Сохранить сэмплы (.wav)", command=self.save_samples, kind="secondary"
        ).pack(side="left", padx=(8, 0))
        Button(
            row, "Показать трассу 14A", command=lambda: self.send("trace list -t 14a -1"),
            kind="ghost",
        ).pack(side="left", padx=(8, 0))
        Button(
            row, "Открыть папку дампов", command=self.app.open_dump_dir, kind="ghost"
        ).pack(side="right")

    # ------------------------------------------------------------------ state
    def start(self, cmd: str) -> None:
        if self.app.session.busy:
            self.app.notify("Дождитесь завершения текущей команды или нажмите «Стоп»")
            return
        self.log.clear()
        if not self.app.send(cmd):
            return
        self._active = True
        self._set_running(True, f"Захват: {cmd}")
        self.log.append_system(
            "Захват запущен. Выполните действие с меткой, затем нажмите «Стоп»."
        )

    def stop(self) -> None:
        self.app.session.stop()
        self.log.append_system("Остановка захвата…")
        self._active = False
        self._set_running(False, "Захват остановлен")

    def _set_running(self, running: bool, text: str) -> None:
        for b in self.buttons:
            b.set_enabled(not running and self.app.session.state in ("ready", "busy"))
        self.stop_btn.set_enabled(running)
        self.status.configure(
            text=text, fg=theme.YELLOW if running else theme.MUTED
        )

    def send(self, cmd: str) -> None:
        if self.app.send(cmd):
            self.log.append_system("→ " + cmd)

    # ------------------------------------------------------------------ files
    def _stamp(self) -> str:
        return _dt.datetime.now().strftime("%Y%m%d-%H%M%S")

    def save_trace(self) -> None:
        path = Path(self.app.settings.dump_dir) / f"trace-{self._stamp()}"
        if self.app.send(f'trace save -f "{path}"'):
            self.log.append_system(f"Сохранение трассы: {path}.trace")

    def save_samples(self) -> None:
        path = Path(self.app.settings.dump_dir) / f"sniff-{self._stamp()}"
        if self.app.send(f'data save --wave -f "{path}"'):
            self.log.append_system(f"Сохранение сэмплов: {path}.wav")

    # ------------------------------------------------------------------ event
    def on_session_event(self, kind: str, payload: tuple) -> None:
        if kind == "line":
            self.log.append_line(payload[0])
        elif kind == "done":
            self._active = False
            self._set_running(False, "Готово к захвату")
        elif kind == "state":
            state = payload[0]
            if state in ("idle", "error"):
                self._set_running(False, "Нет подключения")
                for b in self.buttons:
                    b.set_enabled(False)
            elif not self._active:
                self._set_running(False, "Готово к захвату")

    def on_show(self) -> None:
        state = self.app.session.state
        self._set_running(self._active, "Готово к захвату" if state in ("ready", "busy") else "Нет подключения")

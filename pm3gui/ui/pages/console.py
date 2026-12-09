"""Raw command console."""
from __future__ import annotations

import tkinter as tk
from pathlib import Path

from ...config import DATA_DIR
from .. import theme
from ..console import ConsoleView
from ..dumpbar import DumpBar
from ..widgets import Button
from .base import Page


class ConsolePage(Page):
    key = "console"
    title = "Консоль"
    subtitle = "Прямой ввод команд клиента Proxmark3"

    def build(self) -> None:
        bar = tk.Frame(self, bg=theme.BG)
        bar.pack(fill="x", pady=(0, 8))
        Button(
            bar, "Перезапустить клиент", command=self._restart, kind="secondary"
        ).pack(side="left")
        Button(
            bar, "Перечитать версию", command=lambda: self.app.send("hw version"), kind="ghost"
        ).pack(side="left", padx=(8, 0))
        self.prompt_btn = Button(
            bar, self._prompt_label(), command=self._toggle_prompts, kind="ghost"
        )
        self.prompt_btn.pack(side="left", padx=(8, 0))
        Button(
            bar, "Справка по команде", command=self._help_selected, kind="ghost"
        ).pack(side="right")

        self.dumpbar = DumpBar(self, self.app)
        self.dumpbar.pack(fill="x", pady=(0, 8))

        self.view = ConsoleView(
            self,
            on_send=self.app.send,
            command_provider=self.app.complete_command,
            history_file=DATA_DIR / "console_history.txt",
            show_prompts=self.app.settings.show_prompts,
        )
        self.view.pack(fill="both", expand=True)
        self.view.set_stop_callback(self.app.session.stop)
        self.set_status()

    # ------------------------------------------------------------------ state
    def _prompt_label(self) -> str:
        state = "вкл" if self.app.settings.show_prompts else "выкл"
        return f"Приглашения: {state}"

    def _toggle_prompts(self) -> None:
        self.app.settings.show_prompts = not self.app.settings.show_prompts
        self.view.log.show_prompts = self.app.settings.show_prompts
        self.prompt_btn.set_text(self._prompt_label())
        self.app.settings.save()
        self.app.notify(
            "Строки приглашения " + ("показываются" if self.app.settings.show_prompts else "скрыты")
        )

    def _restart(self) -> None:
        if not self.app.session.running:
            self.app.connect()
            return
        self.app.session.restart()
        self.app.notify("Клиент перезапущен")

    def _help_selected(self) -> None:
        text = self.view.var.get().strip()
        if not text:
            self.app.notify("Введите команду в строке ввода")
            return
        help_text = self.app.catalog.help_for(text)
        if not help_text:
            self.app.notify(f"Справка для «{text}» не найдена")
            return
        for line in help_text.splitlines():
            self.view.log.append_line(line)

    def set_status(self) -> None:
        session = self.app.session
        state = session.state
        if state == "busy":
            self.view.set_status("● выполняется команда", theme.YELLOW, busy=True)
        elif state == "ready":
            self.view.set_status(f"● {session.port or 'офлайн'} · готово", theme.GREEN, busy=False)
        elif state == "starting":
            self.view.set_status("● подключение…", theme.YELLOW, busy=False)
        elif state == "error":
            self.view.set_status("● ошибка", theme.RED, busy=False)
        else:
            self.view.set_status("● не подключено", theme.MUTED, busy=False)

    def insert(self, text: str) -> None:
        self.view.insert(text)
        self.view.focus_input()

    def on_show(self) -> None:
        self.set_status()
        self.view.focus_input()
        if hasattr(self, "dumpbar"):
            self.dumpbar.refresh()

    def on_last_read(self, result) -> None:
        if hasattr(self, "dumpbar"):
            self.dumpbar.on_read(result)

    def on_session_event(self, kind: str, payload: tuple) -> None:
        if kind == "line":
            self.view.log.append_line(payload[0])
        elif kind == "notice":
            self.view.log.append_system(payload[0])
        elif kind == "error":
            self.view.log.append_system("Ошибка: " + payload[0])
        elif kind == "state":
            self.set_status()
        elif kind == "done":
            stopped = payload[2] if len(payload) > 2 else False
            if stopped:
                self.view.log.append_system("Команда прервана")
            self.set_status()

    def on_settings_changed(self) -> None:
        self.view.log.show_prompts = self.app.settings.show_prompts
        self.prompt_btn.set_text(self._prompt_label())

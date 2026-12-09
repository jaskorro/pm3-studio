"""Start screen with device overview and quick actions."""
from __future__ import annotations

import tkinter as tk

from ... import parsing
from .. import theme
from ..widgets import Button, Card, ScrollFrame, StatCard, Tile, section_title
from .base import Page, kv_row


class DashboardPage(Page):
    key = "dashboard"
    title = "Панель управления"
    subtitle = "Состояние устройства и быстрый доступ к основным действиям"

    def build(self) -> None:
        self._device: parsing.DeviceInfo | None = None

        scroll = ScrollFrame(self)
        scroll.pack(fill="both", expand=True)
        body = scroll.body

        banner = tk.Frame(
            body,
            bg=theme.SURFACE,
            highlightbackground=theme.BORDER,
            highlightthickness=1,
        )
        banner.pack(fill="x", pady=(0, 14))
        inner = tk.Frame(banner, bg=theme.SURFACE)
        inner.pack(fill="x", padx=18, pady=14)
        self.banner_dot = tk.Canvas(
            inner, width=12, height=12, bg=theme.SURFACE, highlightthickness=0, bd=0
        )
        self.banner_dot.pack(side="left", padx=(0, 10))
        self._banner_oval = self.banner_dot.create_oval(
            1, 1, 11, 11, fill=theme.MUTED2, outline=""
        )
        text_box = tk.Frame(inner, bg=theme.SURFACE)
        text_box.pack(side="left", fill="x", expand=True)
        self.banner_title = tk.Label(
            text_box,
            text="Устройство не подключено",
            bg=theme.SURFACE,
            fg=theme.TEXT,
            font=theme.FONTS["body_bold"],
            anchor="w",
        )
        self.banner_title.pack(fill="x")
        self.banner_sub = tk.Label(
            text_box,
            text="Подключите Proxmark3 по USB и нажмите «Подключить».",
            bg=theme.SURFACE,
            fg=theme.MUTED,
            font=theme.FONTS["small"],
            anchor="w",
            justify="left",
        )
        self.banner_sub.pack(fill="x")
        self.banner_btn = Button(
            inner, "Подключить", command=self.app.toggle_connection, kind="primary"
        )
        self.banner_btn.pack(side="right", padx=(12, 0))

        stats = tk.Frame(body, bg=theme.BG)
        stats.pack(fill="x", pady=(0, 16))
        self.stat_device = StatCard(stats, "Устройство", "Не подключено", "нет связи")
        self.stat_port = StatCard(stats, "Порт", "—", "COM")
        self.stat_fw = StatCard(stats, "Прошивка", "—", "firmware")
        self.stat_card = StatCard(stats, "Последняя метка", "—", "сканирование")
        for i, card in enumerate(
            (self.stat_device, self.stat_port, self.stat_fw, self.stat_card)
        ):
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0))
            stats.columnconfigure(i, weight=1, uniform="stat")

        quick_head = section_title(
            body, "Быстрые действия", "Частые задачи выполняются в один щелчок"
        )
        quick_head.pack(fill="x", pady=(0, 8))
        tiles = tk.Frame(body, bg=theme.BG)
        tiles.pack(fill="x", pady=(0, 16))
        tile_defs = [
            ("◎", "HF-сканирование", "Определить метку 13.56 МГц и показать UID", theme.ACCENT,
             lambda: self.app.scan("hf")),
            ("◉", "LF-сканирование", "Определить метку 125 кГц", theme.BLUE,
             lambda: self.app.scan("lf")),
            ("⚿", "MIFARE Autopwn", "Подобрать ключи и снять дамп карты", theme.GREEN,
             lambda: self.app.show_page("mifare")),
            ("▤", "Дампы", "Просмотр и сравнение сохранённых дампов", theme.PURPLE,
             lambda: self.app.show_page("dumps")),
            ("⌘", "Все команды", "Полный справочник клиента с поиском", theme.YELLOW,
             lambda: self.app.show_page("commands")),
            ("›_", "Консоль", "Прямой доступ к командной строке Proxmark3", theme.CYAN,
             lambda: self.app.show_page("console")),
        ]
        for i, (icon, title, desc, color, cb) in enumerate(tile_defs):
            tile = Tile(tiles, icon, title, desc, cb, accent=color)
            tile.grid(row=i // 3, column=i % 3, sticky="nsew", padx=(0 if i % 3 == 0 else 8, 0),
                      pady=(0 if i < 3 else 8, 0))
            tiles.columnconfigure(i % 3, weight=1, uniform="tile")

        bottom = tk.Frame(body, bg=theme.BG)
        bottom.pack(fill="both", expand=True)
        bottom.columnconfigure(0, weight=3, uniform="b")
        bottom.columnconfigure(1, weight=2, uniform="b")
        bottom.rowconfigure(0, weight=1)

        details = Card(bottom, "Устройство")
        details.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.detail_labels: dict[str, tk.Label] = {}
        for key, label in (
            ("client", "Клиент"),
            ("firmware", "Прошивка"),
            ("bootrom", "Bootrom"),
            ("os", "Операционная система"),
            ("chip", "Микроконтроллер"),
            ("flash", "Flash"),
            ("fpga", "FPGA"),
            ("port", "Порт"),
        ):
            _k, val = kv_row(details.body, label, "—", font_key="small")
            self.detail_labels[key] = val

        # The live transcript itself lives in the always-visible dock below the
        # pages, so this card mirrors the last read instead of duplicating it.
        read_card = Card(bottom, "Последнее чтение")
        read_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.last_read_title = tk.Label(
            read_card.body,
            text="метка ещё не читалась",
            bg=theme.SURFACE,
            fg=theme.MUTED,
            font=theme.FONTS["body_bold"],
            anchor="w",
            justify="left",
            wraplength=380,
        )
        self.last_read_title.pack(fill="x")
        self.last_read_sub = tk.Label(
            read_card.body,
            text="Нажмите «HF-сканирование» или «LF-сканирование».",
            bg=theme.SURFACE,
            fg=theme.MUTED,
            font=theme.FONTS["small"],
            anchor="w",
            justify="left",
            wraplength=380,
        )
        self.last_read_sub.pack(fill="x", pady=(3, 0))
        self.save_dump_btn = Button(
            read_card.body,
            "Сохранить дамп",
            command=lambda: self.app.save_last_dump(force=True),
            kind="primary",
            small=True,
        )
        self.save_dump_btn.pack(anchor="w", pady=(10, 0))
        self.save_dump_btn.set_enabled(False)
        Button(
            read_card.body,
            "Открыть консоль",
            command=lambda: self.app.show_page("console"),
            kind="ghost",
            small=True,
        ).pack(anchor="w", pady=(6, 0))

    # ------------------------------------------------------------------ state
    def _paint_banner(self, state: str) -> None:
        if state in ("ready", "busy"):
            color, fg = theme.GREEN, theme.GREEN
            title = "Устройство подключено"
            sub = self.app.session.status_text()
            self.banner_btn.set_text("Отключить")
            self.banner_btn.set_kind("secondary")
        elif state == "starting":
            color, fg = theme.YELLOW, theme.YELLOW
            title = "Подключение…"
            sub = "Запуск клиента Proxmark3 и проверка связи с устройством."
            self.banner_btn.set_text("Отмена")
            self.banner_btn.set_kind("secondary")
        elif state == "error":
            color, fg = theme.RED, theme.RED
            title = "Ошибка подключения"
            sub = "Проверьте порт и кабель. Подробности — в консоли."
            self.banner_btn.set_text("Повторить")
            self.banner_btn.set_kind("primary")
        else:
            color, fg = theme.MUTED2, theme.MUTED
            title = "Устройство не подключено"
            sub = "Подключите Proxmark3 по USB и нажмите «Подключить»."
            self.banner_btn.set_text("Подключить")
            self.banner_btn.set_kind("primary")
        try:
            self.banner_dot.itemconfigure(self._banner_oval, fill=color)
        except tk.TclError:
            pass
        self.banner_title.configure(text=title)
        self.banner_sub.configure(text=sub)
        self.banner_title.configure(fg=fg)

    def _update_stats(self) -> None:
        session = self.app.session
        connected = session.state in ("ready", "busy")
        if connected:
            self.stat_device.set("Proxmark3", "подключено")
            self.stat_port.set(session.port or "офлайн", "активный порт")
        else:
            self.stat_device.set("Не подключено", "нет связи")
            self.stat_port.set(session.port or "—", "порт не выбран")
        info = self._device
        if info and info.firmware:
            self.stat_fw.set(info.firmware.split()[0][:18], info.os or "firmware")
        elif session.running:
            self.stat_fw.set("…", "чтение версии")
        else:
            self.stat_fw.set("—", "нет данных")
        card = self.app.last_card
        if card and card.found:
            ident = card.uid or card.em_id
            self.stat_card.set(card.kind or "метка", ident or "без идентификатора")
        else:
            self.stat_card.set("—", "сканирование")
        self.detail_labels["port"].configure(text=session.port or (session.status_text() if session.offline else "—"))

    def _update_device(self, output: str) -> None:
        info = parsing.parse_hw_version(output)
        self._device = info
        vals = {
            "client": info.client,
            "firmware": info.firmware,
            "bootrom": info.bootrom,
            "os": info.os,
            "chip": info.chip,
            "flash": info.flash,
            "fpga": " · ".join(info.fpga),
        }
        for key, val in vals.items():
            self.detail_labels[key].configure(text=val or "—")
        self._update_stats()

    def on_session_event(self, kind: str, payload: tuple) -> None:
        if kind == "state":
            self._paint_banner(payload[0])
            self._update_stats()
        elif kind == "done":
            cmd, output = payload[0], payload[1]
            if cmd.strip().lower().startswith("hw version"):
                self._update_device(output)
        elif kind == "exit":
            self._update_stats()

    # ----------------------------------------------------------- last read
    def on_last_read(self, result) -> None:
        import time as _time

        stamp = _time.strftime("%H:%M:%S", _time.localtime(result.when))
        self.last_read_title.configure(text=result.title, fg=theme.TEXT)
        tail = " · дамп сохранён" if result.dump_files else ""
        self.last_read_sub.configure(text=f"{result.band} · {stamp}{tail}")
        self.save_dump_btn.set_enabled(True)

    def _refresh_last_read(self) -> None:
        result = self.app.last_read
        if result is None:
            self.save_dump_btn.set_enabled(False)
            self.last_read_title.configure(text="метка ещё не читалась", fg=theme.MUTED)
            self.last_read_sub.configure(
                text="Нажмите «HF-сканирование» или «LF-сканирование»."
            )
        else:
            self.on_last_read(result)

    def on_show(self) -> None:
        self._paint_banner(self.app.session.state)
        self._update_stats()
        self._refresh_last_read()
        if self.app.session.last_version_output and not self._device:
            self._update_device(self.app.session.last_version_output)

    def on_settings_changed(self) -> None:
        self._update_stats()

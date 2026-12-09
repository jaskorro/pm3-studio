"""Tag scanner: HF/LF search with parsed results."""
from __future__ import annotations

import datetime as _dt
import tkinter as tk
from pathlib import Path
from tkinter import filedialog

from ... import i18n, parsing
from ...catalog import strip_ansi
from .. import theme
from ..console import LogView
from ..dumpbar import DumpBar
from ..widgets import Button, Card, Chip
from .base import Page


class ScannerPage(Page):
    key = "scanner"
    title = "Сканер меток"
    subtitle = "Автоматическое определение метки в обоих диапазонах"

    def build(self) -> None:
        self._queue: list[str] = []
        self._current = ""
        self._active = False
        self._history: list[parsing.CardInfo] = []
        self._results: list[tuple[str, parsing.CardInfo]] = []
        self.last_info: parsing.CardInfo | None = None

        bar = tk.Frame(self, bg=theme.BG)
        bar.pack(fill="x", pady=(0, 12))
        self.btn_hf = Button(
            bar, "HF · 13.56 МГц", command=lambda: self.start("hf"), kind="primary"
        )
        self.btn_hf.pack(side="left")
        self.btn_lf = Button(
            bar, "LF · 125 кГц", command=lambda: self.start("lf"), kind="primary"
        )
        self.btn_lf.pack(side="left", padx=(8, 0))
        self.btn_both = Button(
            bar, "Оба диапазона", command=lambda: self.start("both"), kind="secondary"
        )
        self.btn_both.pack(side="left", padx=(8, 0))
        self.btn_stop = Button(bar, "Остановить", command=self.stop, kind="danger")
        self.btn_stop.pack(side="left", padx=(8, 0))
        self.btn_stop.set_enabled(False)
        Button(bar, "Сохранить отчёт", command=self.save_report, kind="ghost").pack(
            side="right"
        )

        self.dumpbar = DumpBar(self, self.app)
        self.dumpbar.pack(fill="x", pady=(0, 12))

        main = tk.Frame(self, bg=theme.BG)
        main.pack(fill="x", pady=(0, 12))
        main.columnconfigure(0, weight=3, uniform="c")
        main.columnconfigure(1, weight=2, uniform="c")

        result = Card(main, "Результат", accent=theme.ACCENT)
        result.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self.kind_label = tk.Label(
            result.body,
            text="Сканирование не выполнялось",
            bg=theme.SURFACE,
            fg=theme.TEXT,
            font=theme.FONTS["h1"],
            anchor="w",
            justify="left",
            wraplength=560,
        )
        self.kind_label.pack(fill="x")
        self.status_label = tk.Label(
            result.body,
            text="Приложите метку к антенне и нажмите «HF» или «LF».",
            bg=theme.SURFACE,
            fg=theme.MUTED,
            font=theme.FONTS["small"],
            anchor="w",
            justify="left",
            wraplength=560,
        )
        self.status_label.pack(fill="x", pady=(3, 0))
        self.chips = tk.Frame(result.body, bg=theme.SURFACE)
        self.chips.pack(fill="x", pady=(12, 2))
        self.raw_toggle = Button(
            result.body,
            "Показать исходный вывод ▾",
            command=self._toggle_raw,
            kind="ghost",
            small=True,
        )
        self.raw_toggle.pack(anchor="w", pady=(10, 0))
        self.raw = LogView(result.body, height=8, horizontal=True)
        self._raw_visible = False

        hist = Card(main, "Журнал сканирований")
        hist.grid(row=0, column=1, sticky="nsew")
        self.hist_list = tk.Listbox(
            hist.body,
            bg=theme.CONSOLE_BG,
            fg=theme.TEXT,
            selectbackground=theme.ACCENT_DARK,
            selectforeground="#ffffff",
            font=theme.FONTS["mono_small"],
            bd=0,
            highlightthickness=0,
            activestyle="none",
            height=9,
        )
        self.hist_list.pack(fill="both", expand=True)
        self.hist_list.bind("<Double-Button-1>", lambda _e: self._copy_history())
        tk.Label(
            hist.body,
            text="Двойной щелчок — скопировать UID/ID",
            bg=theme.SURFACE,
            fg=theme.MUTED2,
            font=theme.FONTS["tiny"],
            anchor="w",
        ).pack(fill="x", pady=(6, 0))

        logcard = Card(self, "Вывод клиента")
        logcard.pack(fill="both", expand=True)
        self.log = LogView(logcard.body, height=10, horizontal=True)
        self.log.pack(fill="both", expand=True)

    # ------------------------------------------------------------------ scan
    def start(self, mode: str) -> None:
        if self.app.session.busy:
            self.app.notify("Дождитесь завершения текущей команды или нажмите «Стоп»")
            return
        self._queue = ["hf search", "lf search"] if mode == "both" else [
            "hf search" if mode == "hf" else "lf search"
        ]
        self._active = True
        self._results = []
        self.last_info = None
        self.btn_hf.set_enabled(False)
        self.btn_lf.set_enabled(False)
        self.btn_both.set_enabled(False)
        self.btn_stop.set_enabled(True)
        self.kind_label.configure(text="Сканирование…", fg=theme.YELLOW)
        self.status_label.configure(
            text="Приложите метку к антенне. Определение может занять несколько секунд."
        )
        self._clear_chips()
        self.log.append_system("Сканирование: " + ", ".join(self._queue))
        self._next()

    def _next(self) -> None:
        if not self._queue:
            self._finish()
            return
        cmd = self._queue.pop(0)
        self._current = cmd
        self.status_label.configure(text=f"Выполняется «{cmd}»…")
        if not self.app.send(cmd):
            self._finish()

    def _finish(self) -> None:
        self._active = False
        self._current = ""
        self.btn_hf.set_enabled(True)
        self.btn_lf.set_enabled(True)
        self.btn_both.set_enabled(True)
        self.btn_stop.set_enabled(False)
        found = [(band, info) for band, info in self._results if info.found]
        if found:
            band, info = found[-1]
            self._render_info(band, info)
        elif self._results:
            self.kind_label.configure(text="Метка не найдена", fg=theme.YELLOW)
            self.status_label.configure(
                text="Попробуйте приложить метку ближе к антенне или выбрать другой диапазон."
            )
        else:
            self.kind_label.configure(text="Сканирование остановлено", fg=theme.MUTED)
            self.status_label.configure(text="Результат не получен.")

    def stop(self) -> None:
        self._queue.clear()
        self.app.session.stop()
        self._finish()
        self.status_label.configure(text="Сканирование остановлено.")

    # ------------------------------------------------------------------ event
    def on_session_event(self, kind: str, payload: tuple) -> None:
        if kind == "line" and self._active:
            self.log.append_line(payload[0])
            return
        if kind == "done" and self._active and payload[0] == self._current:
            output = payload[1]
            self._handle_result(self._current, output)
            self.app.root.after(120, self._next)
            return
        if kind == "state":
            self.on_session_event_state(payload[0])
            if payload[0] in ("idle", "error") and self._active:
                self._finish()
        if kind == "exit" and self._active:
            self._finish()

    def _handle_result(self, cmd: str, output: str) -> None:
        info = parsing.parse_scan(strip_ansi(output))
        info.raw = output
        band = "HF" if cmd.startswith("hf") else "LF"
        self._results.append((band, info))
        if not info.found:
            if not any(other.found for _b, other in self._results):
                self.kind_label.configure(
                    text=f"{band}: метка не найдена", fg=theme.YELLOW
                )
                self.status_label.configure(
                    text="Нет ответа. Проверьте положение метки и повторите сканирование."
                )
                self._clear_chips()
            self._add_history(info, band)
            return
        self._render_info(band, info)
        self._add_history(info, band)
        self.app.set_last_card(info)

    def _render_info(self, band: str, info: parsing.CardInfo) -> None:
        self.last_info = info
        kind = info.kind or "Метка"
        self.kind_label.configure(text=kind, fg=theme.GREEN)
        parts = [band]
        if info.protocol:
            parts.append(info.protocol)
        if info.uid:
            parts.append("UID " + info.uid)
        if info.em_id:
            parts.append("ID " + info.em_id)
        self.status_label.configure(text="  ·  ".join(parts))
        self._render_chips(info)

    # ------------------------------------------------------------------ chips
    def _clear_chips(self) -> None:
        for w in self.chips.winfo_children():
            w.destroy()

    def _render_chips(self, info: parsing.CardInfo) -> None:
        self._clear_chips()
        items = info.chips()
        if not items:
            return
        for i, (label, value) in enumerate(items):
            box = tk.Frame(
                self.chips,
                bg=theme.SURFACE2,
                highlightbackground=theme.BORDER,
                highlightthickness=1,
            )
            box.grid(row=i // 3, column=i % 3, sticky="nsew", padx=(0, 6), pady=(0, 6))
            self.chips.columnconfigure(i % 3, weight=1, uniform="chip")
            tk.Label(
                box,
                text=label.upper(),
                bg=theme.SURFACE2,
                fg=theme.MUTED2,
                font=theme.FONTS["tiny"],
                anchor="w",
            ).pack(fill="x", padx=10, pady=(6, 0))
            tk.Label(
                box,
                text=value,
                bg=theme.SURFACE2,
                fg=theme.TEXT,
                font=theme.FONTS["mono_bold"],
                anchor="w",
                justify="left",
                wraplength=190,
            ).pack(fill="x", padx=10, pady=(0, 6))

    def _toggle_raw(self) -> None:
        self._raw_visible = not self._raw_visible
        if self._raw_visible:
            self.raw.pack(fill="x", pady=(8, 0))
            self.raw_toggle.set_text("Скрыть исходный вывод ▴")
        else:
            self.raw.pack_forget()
            self.raw_toggle.set_text("Показать исходный вывод ▾")

    # --------------------------------------------------------------- history
    def _add_history(self, info: parsing.CardInfo, band: str) -> None:
        self._history.append(info)
        stamp = _dt.datetime.now().strftime("%H:%M:%S")
        ident = info.uid or info.em_id or "—"
        kind = info.kind or ("метка не найдена" if not info.found else "неизвестно")
        self.hist_list.insert("end", f"{stamp}  {band}  {kind[:26]:<26}  {ident}")
        self.hist_list.see("end")
        if self.hist_list.size() > 200:
            self.hist_list.delete(0)

    def _copy_history(self) -> None:
        sel = self.hist_list.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx >= len(self._history):
            return
        info = self._history[idx]
        value = info.uid or info.em_id
        if value:
            self.app.root.clipboard_clear()
            self.app.root.clipboard_append(value)
            self.app.notify("Скопировано: " + value)

    # ---------------------------------------------------------------- report
    def save_report(self) -> None:
        text = self.log.get_text().strip()
        if not text:
            self.app.notify("Отчёт пуст — сначала выполните сканирование")
            return
        default = "scan-" + _dt.datetime.now().strftime("%Y%m%d_%H%M%S") + ".txt"
        path = filedialog.asksaveasfilename(
            parent=self,
            title=i18n.tr("Сохранить отчёт"),
            initialdir=self.app.settings.dump_dir,
            initialfile=default,
            defaultextension=".txt",
            filetypes=[
                (i18n.tr("Текст"), "*.txt"),
                (i18n.tr("Все файлы"), "*.*"),
            ],
        )
        if not path:
            return
        try:
            Path(path).write_text(text + "\n", encoding="utf-8")
            self.app.notify("Отчёт сохранён: " + path)
        except Exception as exc:
            self.app.error("Не удалось сохранить отчёт", str(exc))

    # ------------------------------------------------------------------ state
    def on_session_event_state(self, state: str) -> None:
        connected = state in ("ready", "busy")
        for b in (self.btn_hf, self.btn_lf, self.btn_both):
            b.set_enabled(connected and not self._active)

    def on_show(self) -> None:
        self.on_session_event_state(self.app.session.state)
        if hasattr(self, "dumpbar"):
            self.dumpbar.refresh()

    def on_last_read(self, result) -> None:
        if hasattr(self, "dumpbar"):
            self.dumpbar.on_read(result)

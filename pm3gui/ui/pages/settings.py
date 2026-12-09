"""Application settings."""
from __future__ import annotations

import os
import queue
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ... import __version__
from ...config import DATA_DIR
from ...detect import (
    build_env,
    find_client,
    find_proxspace_root,
    list_serial_ports,
)
from .. import theme
from ..antenna import TuneDialog
from ... import i18n
from ..widgets import Button, Card, ScrollFrame
from .base import Page

SCALES = [("Обычный (100%)", "1.0"), ("Крупнее (115%)", "1.15"), ("Мелкий (90%)", "0.9")]
LANGUAGES = [("English", "en"), ("Русский", "ru")]

AUTO_LABEL = "Авто (первый Proxmark3)"
OFFLINE_LABEL = "Без устройства (офлайн)"
OFFLINE_PORT = "__offline__"


class SettingsPage(Page):
    key = "settings"
    title = "Настройки"
    subtitle = "Пути к клиенту, порт и параметры интерфейса"

    def build(self) -> None:
        self.vars: dict[str, tk.Variable] = {}
        self._ports_queue: queue.Queue = queue.Queue()
        self._ports_polling = False
        self._ports_loading = False
        self._pending_select: str | None = None
        self._port_map: dict[str, str] = {}
        scroll = ScrollFrame(self)
        scroll.pack(fill="both", expand=True)

        conn = Card(scroll.body, "Подключение", padx=18, pady=16)
        conn.pack(fill="x", pady=(0, 10))
        self._path_row(conn.body, "Клиент proxmark3.exe", "client_path", is_dir=False)
        self._path_row(conn.body, "Корень ProxSpace", "proxspace_root", is_dir=True)

        port_row = tk.Frame(conn.body, bg=theme.SURFACE)
        port_row.pack(fill="x", pady=(8, 0))
        tk.Label(
            port_row, text="Порт", bg=theme.SURFACE, fg=theme.MUTED,
            font=theme.FONTS["small"], width=24, anchor="w",
        ).pack(side="left")
        self.port_combo = ttk.Combobox(port_row, style="Dark.TCombobox", state="readonly", width=34)
        self.port_combo.pack(side="left")
        Button(port_row, "Обновить", command=self.refresh_ports, kind="ghost", small=True).pack(
            side="left", padx=(8, 0)
        )
        tk.Label(
            port_row, text="Офлайн-режим: выберите «Без устройства»",
            bg=theme.SURFACE, fg=theme.MUTED2, font=theme.FONTS["tiny"],
        ).pack(side="left", padx=(10, 0))

        self._check(conn.body, "auto_connect", "Подключаться автоматически при запуске")
        self._check(conn.body, "auto_scan_on_connect", "Сканировать метку сразу после подключения")
        self._check(conn.body, "confirm_dangerous", "Спрашивать подтверждение перед записью на карту")
        self._check(conn.body, "show_prompts", "Показывать строки приглашения в консоли")
        self._check(conn.body, "auto_save_dump", "Сохранять дамп автоматически после успешного чтения")
        self._check(conn.body, "log_dock_open", "Показывать живой журнал внизу окна")

        paths = Card(scroll.body, "Папки", padx=18, pady=16)
        paths.pack(fill="x", pady=(0, 10))
        self._path_row(paths.body, "Папка дампов", "dump_dir", is_dir=True)
        self._path_row(paths.body, "Рабочая папка сессии", "workdir", is_dir=True)

        ui = Card(scroll.body, "Интерфейс", padx=18, pady=16)
        ui.pack(fill="x", pady=(0, 10))
        lang_row = tk.Frame(ui.body, bg=theme.SURFACE)
        lang_row.pack(fill="x")
        tk.Label(
            lang_row, text="Язык интерфейса", bg=theme.SURFACE, fg=theme.MUTED,
            font=theme.FONTS["small"], width=24, anchor="w",
        ).pack(side="left")
        self.lang_combo = ttk.Combobox(
            lang_row, style="Dark.TCombobox", state="readonly", width=24,
            values=[label for label, _v in LANGUAGES],
        )
        self.lang_combo.pack(side="left")
        tk.Label(
            lang_row, text="Применяется сразу после сохранения", bg=theme.SURFACE,
            fg=theme.MUTED2, font=theme.FONTS["tiny"],
        ).pack(side="left", padx=(10, 0))

        row = tk.Frame(ui.body, bg=theme.SURFACE)
        row.pack(fill="x", pady=(8, 0))
        tk.Label(
            row, text="Масштаб шрифтов", bg=theme.SURFACE, fg=theme.MUTED,
            font=theme.FONTS["small"], width=24, anchor="w",
        ).pack(side="left")
        self.scale_combo = ttk.Combobox(
            row, style="Dark.TCombobox", state="readonly", width=24,
            values=[i18n.tr(label) for label, _v in SCALES],
        )
        self.scale_combo.pack(side="left")
        tk.Label(
            row, text="Применяется после перезапуска", bg=theme.SURFACE,
            fg=theme.MUTED2, font=theme.FONTS["tiny"],
        ).pack(side="left", padx=(10, 0))

        ant = Card(scroll.body, "Антенна", padx=18, pady=16)
        ant.pack(fill="x", pady=(0, 10))
        tk.Label(
            ant.body,
            text="Измерение напряжения на катушках и подсказки по подстройке. "
                 "Для LF вращайте подстроечный конденсатор, пока индикатор не станет зелёным.",
            bg=theme.SURFACE, fg=theme.MUTED, font=theme.FONTS["small"],
            anchor="w", justify="left", wraplength=880,
        ).pack(fill="x", pady=(0, 10))
        ant_row = tk.Frame(ant.body, bg=theme.SURFACE)
        ant_row.pack(fill="x")
        Button(
            ant_row, "Настроить LF-антенну", command=lambda: self.open_tuner("lf"),
            kind="primary", small=True,
        ).pack(side="left")
        Button(
            ant_row, "Проверить HF-антенну", command=lambda: self.open_tuner("hf"),
            kind="secondary", small=True,
        ).pack(side="left", padx=(8, 0))

        about = Card(scroll.body, "О программе", padx=18, pady=16)
        about.pack(fill="x", pady=(0, 10))
        self.about_label = tk.Label(
            about.body,
            text="",
            bg=theme.SURFACE,
            fg=theme.MUTED,
            font=theme.FONTS["small"],
            anchor="w",
            justify="left",
            wraplength=900,
        )
        self.about_label.pack(fill="x")
        row2 = tk.Frame(about.body, bg=theme.SURFACE)
        row2.pack(fill="x", pady=(10, 0))
        Button(row2, "Открыть папку данных", command=self.open_data_dir, kind="ghost", small=True).pack(
            side="left"
        )
        Button(row2, "Открыть папку дампов", command=self.app.open_dump_dir, kind="ghost", small=True).pack(
            side="left", padx=(8, 0)
        )

        actions = tk.Frame(self, bg=theme.BG)
        # Reserve space at the bottom before the expanding scroll area.
        actions.pack(side="bottom", fill="x", pady=(10, 0), before=scroll)
        Button(actions, "Сохранить", command=self.save, kind="primary").pack(side="left")
        Button(actions, "Отменить", command=self.load, kind="secondary").pack(
            side="left", padx=(8, 0)
        )
        Button(actions, "Определить автоматически", command=self.autodetect, kind="ghost").pack(
            side="left", padx=(8, 0)
        )
        Button(actions, "Сбросить настройки", command=self.reset, kind="danger").pack(
            side="right"
        )

    # ------------------------------------------------------------------ build
    def _row(self, parent: tk.Misc, label: str) -> tk.Frame:
        row = tk.Frame(parent, bg=theme.SURFACE)
        row.pack(fill="x", pady=(6, 0))
        tk.Label(
            row, text=label, bg=theme.SURFACE, fg=theme.MUTED,
            font=theme.FONTS["small"], width=24, anchor="w",
        ).pack(side="left")
        return row

    def _path_row(self, parent: tk.Misc, label: str, key: str, is_dir: bool) -> None:
        row = self._row(parent, label)
        var = tk.StringVar()
        self.vars[key] = var
        ttk.Entry(row, textvariable=var, style="Dark.TEntry", font=theme.FONTS["small"]).pack(
            side="left", fill="x", expand=True
        )
        Button(
            row, "…", command=lambda: self._browse(var, is_dir), kind="ghost", small=True, padx=9
        ).pack(side="left", padx=(6, 0))

    def _check(self, parent: tk.Misc, key: str, label: str) -> None:
        var = tk.BooleanVar()
        self.vars[key] = var
        tk.Checkbutton(
            parent,
            text=label,
            variable=var,
            bg=theme.SURFACE,
            fg=theme.TEXT,
            activebackground=theme.SURFACE,
            activeforeground=theme.TEXT,
            selectcolor=theme.SURFACE2,
            font=theme.FONTS["small"],
            bd=0,
            highlightthickness=0,
            anchor="w",
        ).pack(fill="x", pady=(8, 0))

    def _browse(self, var: tk.StringVar, is_dir: bool) -> None:
        current = var.get().strip()
        initial = current if is_dir else str(Path(current).parent) if current else ""
        if is_dir:
            path = filedialog.askdirectory(
                parent=self,
                title=i18n.tr("Выберите папку"),
                initialdir=initial or None,
            )
        else:
            path = filedialog.askopenfilename(
                parent=self,
                title=i18n.tr("Выберите proxmark3.exe"),
                initialdir=initial or None,
                filetypes=[
                    (i18n.tr("Исполняемый файл"), "*.exe"),
                    (i18n.tr("Все файлы"), "*.*"),
                ],
            )
        if path:
            var.set(os.path.normpath(path))

    # ------------------------------------------------------------------- load
    def load(self) -> None:
        s = self.app.settings
        for key in ("client_path", "proxspace_root", "dump_dir", "workdir"):
            self.vars[key].set(str(getattr(s, key)))
        for key in (
            "auto_connect",
            "auto_scan_on_connect",
            "confirm_dangerous",
            "show_prompts",
            "auto_save_dump",
            "log_dock_open",
        ):
            self.vars[key].set(bool(getattr(s, key)))
        self.refresh_ports(select=s.port)
        current_scale = None
        for label, value in SCALES:
            if abs(float(value) - float(s.ui_scale)) < 0.001:
                current_scale = i18n.tr(label)
        self.scale_combo.configure(values=[i18n.tr(label) for label, _ in SCALES])
        self.scale_combo.set(current_scale or i18n.tr(SCALES[0][0]))
        code = "en" if str(s.language).lower().startswith("en") else "ru"
        lang = next((label for label, value in LANGUAGES if value == code), LANGUAGES[0][0])
        self.lang_combo.set(lang)
        from ...catalog import get_catalog

        cat = get_catalog()
        client = cat.version.split()[0] if cat.version else i18n.tr("неизвестен")
        template = i18n.tr(
            "PM3 - studio {version}  ·  Jaskorro client  ·  GUI для Proxmark3 (Iceman).\n"
            "Каталог команд: {count} шт., клиент {client}\n"
            "Данные приложения: {data}"
        )
        self.about_label.configure(
            text=template.format(
                version=__version__,
                count=len(cat.commands),
                client=client,
                data=DATA_DIR,
            )
        )

    def refresh_ports(self, select: str | None = None) -> None:
        """Refresh the port list without blocking the UI thread."""
        self._pending_select = select
        self._ports_loading = True
        q: "queue.Queue[list[dict]]" = queue.Queue()
        self._ports_queue = q
        searching = i18n.tr("Поиск портов…")
        self.port_combo.configure(
            values=[i18n.tr(AUTO_LABEL), searching, i18n.tr(OFFLINE_LABEL)]
        )
        self.port_combo.set(searching)
        threading.Thread(
            target=self._ports_worker, args=(q,), name="settings-ports", daemon=True
        ).start()
        if not self._ports_polling:
            self._ports_polling = True
            self.after(40, self._poll_ports)

    def _ports_worker(self, q: "queue.Queue[list[dict]]") -> None:
        try:
            ports = list_serial_ports()
        except Exception:
            ports = []
        q.put(ports)

    def _poll_ports(self) -> None:
        q = getattr(self, "_ports_queue", None)
        if q is None:
            self._ports_polling = False
            return
        try:
            ports = q.get_nowait()
        except queue.Empty:
            self.after(50, self._poll_ports)
            return
        self._ports_polling = False
        if q is not self._ports_queue:
            # a newer refresh superseded this one
            return
        self._apply_ports(ports, getattr(self, "_pending_select", None))

    def _apply_ports(self, ports: list[dict], select: str | None = None) -> None:
        self._ports_loading = False
        self.app.ports = ports
        auto = i18n.tr(AUTO_LABEL)
        offline = i18n.tr(OFFLINE_LABEL)
        labels = [auto]
        mapping = {auto: ""}
        for p in ports:
            name = p["port"]
            if p.get("is_pm3"):
                name += " · Proxmark3"
            labels.append(name)
            mapping[name] = p["port"]
        target = self.app.settings.port if select is None else select
        if target and target != OFFLINE_PORT and target not in mapping.values():
            # Keep a configured port selectable even if enumeration missed it
            # (device busy, driver not reporting yet, ...).
            suffix = i18n.tr("сохранён")
            labels.append(f"{target} · {suffix}")
            mapping[f"{target} · {suffix}"] = target
        labels.append(offline)
        mapping[offline] = OFFLINE_PORT
        self._port_map = mapping
        self.port_combo.configure(values=labels)
        desired = offline if target == OFFLINE_PORT else auto
        if target and target != OFFLINE_PORT:
            for label, value in mapping.items():
                if value == target:
                    desired = label
                    break
        self.port_combo.set(desired)

    def _selected_port(self) -> str:
        label = self.port_combo.get()
        return getattr(self, "_port_map", {}).get(label, "")

    # ------------------------------------------------------------------- save
    def save(self) -> None:
        s = self.app.settings
        for key in ("client_path", "proxspace_root", "dump_dir", "workdir"):
            value = str(self.vars[key].get()).strip()
            setattr(s, key, value)
        for key in (
            "auto_connect",
            "auto_scan_on_connect",
            "confirm_dangerous",
            "show_prompts",
            "auto_save_dump",
            "log_dock_open",
        ):
            setattr(s, key, bool(self.vars[key].get()))
        s.port = self._selected_port()
        lang_label = self.lang_combo.get()
        s.language = next(
            (value for label, value in LANGUAGES if label == lang_label), "en"
        )
        label = self.scale_combo.get()
        for lab, value in SCALES:
            if lab == label or i18n.tr(lab) == label:
                s.ui_scale = float(value)
        s.ensure_dirs()
        s.save()
        self.app.apply_settings()
        self.app.notify("Настройки сохранены")

    def autodetect(self) -> None:
        root = find_proxspace_root(self.vars["proxspace_root"].get().strip())
        client = find_client(self.vars["client_path"].get().strip(), root)
        if root:
            self.vars["proxspace_root"].set(root)
        if client:
            self.vars["client_path"].set(client)
        self.refresh_ports()
        if root or client:
            self.app.notify("Пути определены — не забудьте сохранить")
        else:
            self.app.notify("ProxSpace не найден автоматически")

    def reset(self) -> None:
        if not messagebox.askyesno(
            i18n.tr("Сбросить настройки"),
            i18n.tr("Вернуть все настройки к значениям по умолчанию?"),
            parent=self,
        ):
            return
        from ...config import Settings

        defaults = Settings()
        self.app.settings = defaults
        self.app.settings.save()
        self.load()
        self.app.apply_settings()
        self.app.notify("Настройки сброшены")

    def open_data_dir(self) -> None:
        try:
            subprocess.Popen(["explorer", str(DATA_DIR)])
        except Exception as exc:
            self.app.error("Не удалось открыть папку", str(exc))

    def open_tuner(self, band: str) -> None:
        if not self.app.session.running:
            self.app.notify("Сначала подключитесь к устройству", error=True)
            return
        win = TuneDialog(self, self.app, band)
        win.focus_set()

    # ------------------------------------------------------------------ hooks
    def on_show(self) -> None:
        self.load()

    def on_settings_changed(self) -> None:
        self.load()

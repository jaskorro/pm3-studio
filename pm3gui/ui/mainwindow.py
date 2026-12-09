"""Main application window: sidebar, header, page switching and session glue."""
from __future__ import annotations

import queue
import subprocess
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

import os

from .. import __app_name__, __version__, i18n
from ..catalog import get_catalog
from ..config import DATA_DIR, LOGS_DIR, Settings, bundled_path
from ..detect import build_env, find_client, find_proxspace_root, list_serial_ports
from ..parsing import CardInfo, parse_hw_version
from ..reader import ReadResult, is_read_command, make_result, save_read_dump
from ..session import Pm3Session
from . import theme
from .docklog import LogDock
from .pages import PAGE_CLASSES
from .widgets import Button, Dot, NavItem

AUTO_PORT = "__auto__"
OFFLINE_PORT = "__offline__"
AUTO_LABEL = "Авто (первый Proxmark3)"
OFFLINE_LABEL = "Без устройства (офлайн)"

NAV_SECTIONS = [
    (
        "ОБЗОР",
        [
            ("dashboard", "▦", "Панель"),
            ("scanner", "◎", "Сканер меток"),
        ],
    ),
    (
        "РАБОТА",
        [
            ("hf", "◈", "HF · 13.56 МГц"),
            ("lf", "◇", "LF · 125 кГц"),
            ("mifare", "▣", "MIFARE"),
            ("dumps", "▤", "Дампы"),
            ("sniffer", "◉", "Сниффер"),
        ],
    ),
    (
        "ИНСТРУМЕНТЫ",
        [
            ("commands", "≡", "Все команды"),
            ("console", "❯", "Консоль"),
            ("firmware", "⬆", "Прошивка"),
            ("settings", "⚙", "Настройки"),
        ],
    ),
]


class MainWindow:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.settings: Settings = Settings.load()
        self.settings.ensure_dirs()
        i18n.load()
        i18n.set_language(self.settings.language)
        theme.init(root, scale=float(self.settings.ui_scale or 1.0))

        self.catalog = get_catalog()
        self.session = Pm3Session()
        self.pages: dict[str, object] = {}
        self.nav_items: dict[str, NavItem] = {}
        self.current_page = ""
        self.last_card: CardInfo | None = None
        self.last_read: ReadResult | None = None
        self._dump_before: set[str] = set()
        self._auto_saved: dict[str, float] = {}
        self.ports: list[dict] = []
        self.client_path = ""
        self.proxspace_root = ""
        self.device_info = None
        self._port_map: dict[str, str] = {}
        self._done_cb = None
        self._bg_queue: "queue.Queue[tuple]" = queue.Queue()
        self._toast_after = None
        self._auto_scan_done = False
        self._closing = False

        self._configure_window()
        self._build_layout()
        self._bind_shortcuts()
        self.refresh_detection()

        self.show_page(self.settings.last_page or "dashboard", remember=False)
        self.root.after(60, self._tick)
        if self.settings.auto_connect and not os.environ.get("PM3GUI_NO_AUTOCONNECT"):
            self.root.after(700, self.connect)
        threading.Thread(target=self._load_ports_bg, daemon=True).start()

    # ------------------------------------------------------------------ window
    def _configure_window(self) -> None:
        root = self.root
        root.title(f"{__app_name__} — Proxmark3")
        root.configure(bg=theme.BG)
        root.minsize(1180, 740)
        geo = self.settings.window_geometry or "1320x860"
        try:
            root.geometry(geo)
        except tk.TclError:
            root.geometry("1320x860")
        if "+" not in geo:
            root.update_idletasks()
            w, h = root.winfo_width(), root.winfo_height()
            x = max(0, (root.winfo_screenwidth() - w) // 2)
            y = max(0, (root.winfo_screenheight() - h) // 2 - 20)
            root.geometry(f"+{x}+{y}")
        try:
            icon = bundled_path("assets", "app.ico")
            if icon.is_file():
                root.iconbitmap(default=str(icon))
        except Exception:
            pass
        root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _build_layout(self) -> None:
        self.sidebar = tk.Frame(self.root, bg=theme.SIDEBAR, width=238)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        logo = tk.Frame(self.sidebar, bg=theme.SIDEBAR)
        logo.pack(fill="x", padx=18, pady=(20, 2))
        tk.Label(logo, text="PM3", bg=theme.SIDEBAR, fg=theme.ACCENT,
                 font=theme.FONTS["display"]).pack(side="left")
        tk.Label(logo, text="STUDIO", bg=theme.SIDEBAR, fg=theme.TEXT,
                 font=theme.FONTS["h3"]).pack(side="left", padx=(7, 0), pady=(9, 0))
        tk.Label(
            self.sidebar,
            text="графическая оболочка Proxmark3",
            bg=theme.SIDEBAR,
            fg=theme.MUTED2,
            font=theme.FONTS["tiny"],
            anchor="w",
        ).pack(fill="x", padx=20, pady=(0, 12))

        footer = tk.Frame(self.sidebar, bg=theme.SIDEBAR)
        footer.pack(side="bottom", fill="x", padx=16, pady=16)
        tk.Frame(footer, bg=theme.BORDER, height=1).pack(fill="x", pady=(0, 10))
        self.side_status = tk.Label(
            footer,
            text="Не подключено",
            bg=theme.SIDEBAR,
            fg=theme.MUTED,
            font=theme.FONTS["small"],
            anchor="w",
        )
        self.side_status.pack(fill="x")
        tk.Label(
            footer,
            text=f"Jaskorro client v{__version__}",
            bg=theme.SIDEBAR,
            fg=theme.MUTED2,
            font=theme.FONTS["tiny"],
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        nav = tk.Frame(self.sidebar, bg=theme.SIDEBAR)
        nav.pack(fill="both", expand=True, padx=(0, 0))
        for section, items in NAV_SECTIONS:
            tk.Label(
                nav,
                text=section,
                bg=theme.SIDEBAR,
                fg=theme.MUTED2,
                font=theme.FONTS["tiny"],
                anchor="w",
            ).pack(fill="x", padx=20, pady=(10, 4))
            for key, icon, label in items:
                item = NavItem(nav, icon, label, lambda k=key: self.show_page(k))
                item.pack(fill="x", padx=(10, 12), pady=1)
                self.nav_items[key] = item

        main = tk.Frame(self.root, bg=theme.BG)
        main.pack(side="left", fill="both", expand=True)
        self.main = main

        header = tk.Frame(main, bg=theme.BG)
        header.pack(fill="x", padx=24, pady=(18, 0))
        titles = tk.Frame(header, bg=theme.BG)
        titles.pack(side="left", fill="x", expand=True)
        self.header_title = tk.Label(
            titles, text="", bg=theme.BG, fg=theme.TEXT,
            font=theme.FONTS["display"], anchor="w",
        )
        self.header_title.pack(fill="x")
        self.header_sub = tk.Label(
            titles, text="", bg=theme.BG, fg=theme.MUTED,
            font=theme.FONTS["small"], anchor="w", justify="left",
        )
        self.header_sub.pack(fill="x", pady=(1, 0))

        right = tk.Frame(header, bg=theme.BG)
        right.pack(side="right", padx=(16, 0))

        self.stop_btn = Button(right, "Стоп", command=self.stop_command, kind="danger", small=True,
                               width=7)
        self.stop_btn.pack(side="right", padx=(8, 0))
        self.stop_btn.set_enabled(False)
        self.connect_btn = Button(
            right, "Подключить", command=self.toggle_connection, kind="primary", small=True,
            width=12,
        )
        self.connect_btn.pack(side="right", padx=(8, 0))

        self.port_var = tk.StringVar()
        self.port_combo = ttk.Combobox(
            right,
            textvariable=self.port_var,
            state="readonly",
            width=23,
            style="Dark.TCombobox",
            font=theme.FONTS["small"],
        )
        self.port_combo.pack(side="right")
        self.port_combo.bind("<<ComboboxSelected>>", self._on_port_selected)
        self.port_combo.bind("<Button-1>", lambda _e: self.refresh_ports_async())

        pill = tk.Frame(right, bg=theme.SURFACE, highlightbackground=theme.BORDER, highlightthickness=1)
        pill.pack(side="right", padx=(0, 12))
        self.pill_dot = Dot(pill, theme.MUTED2, 10)
        self.pill_dot.pack(side="left", padx=(10, 6), pady=6)
        self.pill_label = tk.Label(
            pill, text="Не подключено", bg=theme.SURFACE, fg=theme.MUTED,
            font=theme.FONTS["small"], anchor="w",
        )
        self.pill_label.pack(side="left", padx=(0, 10))

        self.dock = LogDock(main, self, open_state=self.settings.log_dock_open)
        self.dock.pack(side="bottom", fill="x", padx=24, pady=(0, 10))

        self.content = tk.Frame(main, bg=theme.BG)
        self.content.pack(fill="both", expand=True, padx=24, pady=(14, 18))

        self.toast = tk.Label(
            main,
            text="",
            bg=theme.SURFACE3,
            fg=theme.TEXT,
            font=theme.FONTS["small"],
            justify="left",
            wraplength=460,
            padx=14,
            pady=9,
            bd=0,
        )

        for cls in PAGE_CLASSES:
            page = cls(self.content, self)
            self.pages[cls.key] = page

        self._update_port_values()
        self._update_connection_ui()

    # ------------------------------------------------------------------- pages
    def show_page(self, key: str, remember: bool = True) -> None:
        page = self.pages.get(key)
        if page is None:
            return
        if self.current_page == key:
            self.header_title.configure(text=i18n.tr(page.title))
            self.header_sub.configure(text=i18n.tr(page.subtitle))
            page.on_show()
            return
        if self.current_page:
            old = self.pages[self.current_page]
            old.on_hide()
            old.pack_forget()
        page.pack(fill="both", expand=True)
        try:
            page.on_show()
        except Exception as exc:  # keep the UI alive
            self.notify(f"Ошибка страницы: {exc}", error=True)
        self.current_page = key
        self.header_title.configure(text=i18n.tr(page.title))
        self.header_sub.configure(text=i18n.tr(page.subtitle))
        for k, item in self.nav_items.items():
            item.set_active(k == key)
        if remember:
            self.settings.last_page = key
        page.focus_set()

    def goto(self, key: str) -> None:
        self.show_page(key)

    # ------------------------------------------------------------------ session
    def refresh_detection(self) -> None:
        root = find_proxspace_root(self.settings.proxspace_root)
        client = find_client(self.settings.client_path, root)
        self.proxspace_root = root
        self.client_path = client
        if root and not self.settings.proxspace_root:
            self.settings.proxspace_root = root
        if client and not self.settings.client_path:
            self.settings.client_path = client

    def _load_ports_bg(self) -> None:
        try:
            ports = list_serial_ports()
        except Exception:
            ports = []
        self._bg_queue.put(("ports", ports))

    def refresh_ports_async(self) -> None:
        threading.Thread(target=self._load_ports_bg, daemon=True).start()

    def _update_port_values(self) -> None:
        auto = i18n.tr(AUTO_LABEL)
        offline = i18n.tr(OFFLINE_LABEL)
        labels = [auto]
        mapping = {auto: AUTO_PORT}
        for p in self.ports:
            label = p["port"]
            if p.get("is_pm3"):
                label += " · Proxmark3"
            labels.append(label)
            mapping[label] = p["port"]
        wanted = self.settings.port
        if wanted and wanted != OFFLINE_PORT and wanted not in mapping.values():
            # A configured port must stay selectable even when enumeration
            # cannot see it right now (busy device, slow driver, ...).
            labels.append(f"{wanted} · сохранён")
            mapping[f"{wanted} · сохранён"] = wanted
        labels.append(offline)
        mapping[offline] = OFFLINE_PORT
        self._port_map = mapping
        self.port_combo.configure(values=labels)
        desired = self._label_for_setting(self.settings.port)
        if self.port_var.get() not in labels:
            self.port_var.set(desired)
        elif not self.session.running:
            self.port_var.set(desired)

    def _label_for_setting(self, value: str) -> str:
        if value == OFFLINE_PORT:
            return i18n.tr(OFFLINE_LABEL)
        if not value or value == AUTO_PORT:
            return i18n.tr(AUTO_LABEL)
        for label, code in self._port_map.items():
            if code == value:
                return label
        return i18n.tr(AUTO_LABEL)

    def _on_port_selected(self, _event=None) -> None:
        if self.session.running:
            self.notify("Сначала отключите устройство, чтобы сменить порт")
            self.port_var.set(self._label_for_setting(self.settings.port))
            return
        code = self._port_map.get(self.port_var.get(), AUTO_PORT)
        self.settings.port = "" if code == AUTO_PORT else code
        self.settings.save()

    def current_port(self) -> str:
        """Resolve the currently selected port to a COM name ("" = offline)."""
        code = self._port_map.get(self.port_var.get(), AUTO_PORT)
        if code == OFFLINE_PORT:
            return ""
        if code == AUTO_PORT or not code:
            for p in self.ports:
                if p.get("is_pm3"):
                    return p["port"]
            return ""
        return code

    def toggle_connection(self) -> None:
        if self.session.running or self.session.state == "starting":
            self.disconnect()
        else:
            self.connect()

    def connect(self) -> None:
        if self.session.running or self.session.state == "starting":
            return
        if not self.client_path or not Path(self.client_path).is_file():
            self.refresh_detection()
        if not self.client_path or not Path(self.client_path).is_file():
            self.error(
                "Клиент Proxmark3 не найден",
                "Укажите путь к proxmark3.exe в разделе «Настройки». "
                "Обычно это D:\\ProxSpace\\pm3\\client\\proxmark3.exe.",
            )
            self.show_page("settings")
            return
        if not self.ports:
            try:
                self.ports = list_serial_ports()
                self._update_port_values()
            except Exception:
                pass
        port = self.current_port()
        code = self._port_map.get(self.port_var.get(), AUTO_PORT)
        if not port and code != OFFLINE_PORT:
            if code == AUTO_PORT:
                self.error(
                    "Устройство не найдено",
                    "Proxmark3 не обнаружен ни на одном COM-порту.\n\n"
                    "Проверьте USB-кабель и выберите порт вручную в шапке окна "
                    "или подключитесь в офлайн-режиме.",
                )
            else:
                self.notify("Порт не выбран — запуск в офлайн-режиме")
            return
        env = build_env(self.proxspace_root)
        log_path = LOGS_DIR / f"session-{__import__('time').strftime('%Y%m%d')}.log"
        self._auto_scan_done = False
        self.session.start(
            self.client_path,
            port,
            env,
            self.settings.workdir,
            str(log_path),
            initial_cmd="hw version",
        )
        if code == OFFLINE_PORT:
            self.settings.port = OFFLINE_PORT
        elif code == AUTO_PORT:
            self.settings.port = ""
        else:
            self.settings.port = port
        self.settings.save()
        self._update_connection_ui()
        if port:
            self.notify(f"Подключение к {port}…")
        else:
            self.notify("Запуск в офлайн-режиме")

    def disconnect(self) -> None:
        self.session.shutdown()
        self._update_connection_ui()
        self.notify("Отключено")

    def stop_command(self) -> None:
        self.session.stop()
        self.notify("Отправлена остановка команды")

    def restart_client(self) -> None:
        if not self.session.running:
            self.connect()
            return
        self.notify("Перезапуск клиента…")
        self.session.restart()

    def send(self, cmd: str, on_done=None, force_marker: bool | None = None) -> bool:
        cmd = cmd.strip()
        if not cmd:
            return False
        if not self.session.running:
            self.notify("Нет подключения к устройству", error=True)
            return False
        ok = self.session.send(cmd, force_marker=force_marker)
        if ok and on_done is not None:
            # Tie the callback to this exact command: a "done" event from a
            # previous command may still be queued.
            self._done_cb = (cmd.strip().lower(), on_done)
        return ok

    def update_connection_ui(self) -> None:
        self._update_connection_ui()

    def _update_connection_ui(self) -> None:
        state = self.session.state
        running = self.session.running
        colors = {
            "idle": theme.MUTED2,
            "starting": theme.YELLOW,
            "ready": theme.GREEN,
            "busy": theme.YELLOW,
            "error": theme.RED,
        }
        color = colors.get(state, theme.MUTED2)
        try:
            self.pill_dot.set_color(color)
        except tk.TclError:
            pass
        self.pill_label.configure(text=self.session.status_text(), fg=color)
        self.side_status.configure(
            text=self.session.status_text(),
            fg=color if state != "idle" else theme.MUTED,
        )
        if state == "starting":
            self.connect_btn.set_text("Отмена")
            self.connect_btn.set_kind("secondary")
        elif running:
            self.connect_btn.set_text("Отключить")
            self.connect_btn.set_kind("secondary")
        else:
            self.connect_btn.set_text("Подключить")
            self.connect_btn.set_kind("primary")
        self.stop_btn.set_enabled(self.session.busy)
        try:
            self.port_combo.configure(state="disabled" if running else "readonly")
        except tk.TclError:
            pass
        if running and self.session.port:
            for label, code in self._port_map.items():
                if code == self.session.port:
                    self.port_var.set(label)
                    break
        title = f"{__app_name__} — Proxmark3"
        if running and self.session.port:
            title += f"  ·  {self.session.port}"
        self.root.title(title)

    # ------------------------------------------------------------------- events
    def _tick(self) -> None:
        if self._closing:
            return
        try:
            while True:
                kind, *payload = self.session.events.get_nowait()
                self._handle_event(kind, tuple(payload))
        except queue.Empty:
            pass
        try:
            while True:
                kind, payload = self._bg_queue.get_nowait()
                if kind == "ports":
                    self.ports = payload
                    self._update_port_values()
        except queue.Empty:
            pass
        if i18n.LANG != "ru":
            # keep late/dynamic labels translated without patching Tk itself
            self._i18n_ticks = getattr(self, "_i18n_ticks", 0) + 1
            if self._i18n_ticks % 10 == 0:
                i18n.sweep(self.root)
        self.root.after(60, self._tick)

    def apply_language(self) -> None:
        """Switch the interface language and repaint the existing widgets."""
        i18n.load()
        i18n.set_language(self.settings.language)
        i18n.retranslate(self.root)
        self._update_port_values()
        for page in self.pages.values():
            try:
                page.on_settings_changed()
            except Exception:
                pass
        if self.current_page:
            self.show_page(self.current_page, remember=False)

    def _handle_event(self, kind: str, payload: tuple) -> None:
        if kind == "state":
            self._update_connection_ui()
            state = payload[0]
            if (
                state == "ready"
                and self.settings.auto_scan_on_connect
                and not self._auto_scan_done
            ):
                self._auto_scan_done = True
                self.root.after(300, lambda: self.scan("hf"))
        elif kind == "sent":
            # remember which dump files existed before the command
            self._dump_before = self._dumps_snapshot()
        elif kind == "done":
            cmd = str(payload[0]) if payload else ""
            output = str(payload[1]) if len(payload) > 1 else ""
            stopped = bool(payload[2]) if len(payload) > 2 else False
            callbacks = None
            pending = self._done_cb
            if pending is not None and pending[0] == cmd.strip().lower():
                self._done_cb = None
                callbacks = pending[1]
            if cmd.strip().lower().startswith("hw version"):
                try:
                    self.device_info = parse_hw_version(output)
                except Exception:
                    self.device_info = None
                self._update_connection_ui()
            if callbacks:
                try:
                    callbacks(cmd, output, stopped)
                except Exception as exc:
                    self.notify(f"Ошибка обработчика: {exc}", error=True)
            if not stopped:
                try:
                    self._after_command(cmd, output)
                except Exception as exc:
                    self.notify(f"Ошибка обработки результата: {exc}", error=True)
            self._update_connection_ui()
        elif kind == "exit":
            code = payload[0] if payload else None
            msg = payload[1] if len(payload) > 1 else ""
            if msg:
                self.notify(msg, error=True)
            self._update_connection_ui()
        elif kind == "notice":
            if payload:
                self.notify(str(payload[0]))
        elif kind == "error":
            if payload:
                text = str(payload[0])
                self.notify(text, error=True)
                page = self.pages.get("console")
                if page is not None:
                    page.on_session_event("error", (text,))
        try:
            self.dock.on_event(kind, payload)
        except Exception:
            pass
        for page in self.pages.values():
            try:
                page.on_session_event(kind, payload)
            except Exception:
                pass

    # ------------------------------------------------------------------- dumps
    def _dumps_snapshot(self) -> set[str]:
        try:
            folder = Path(self.settings.dump_dir)
            return {p.name for p in folder.iterdir() if p.is_file()}
        except Exception:
            return set()

    def _after_command(self, cmd: str, output: str) -> None:
        """React to a finished command: new files and successful tag reads."""
        created = self._dumps_snapshot() - self._dump_before
        if created:
            names = sorted(created)
            self.notify("Клиент сохранил: " + ", ".join(names[:3]))
            page = self.pages.get("dumps")
            if page is not None:
                try:
                    page.refresh()
                except Exception:
                    pass
        elif " dump" in " " + cmd.lower() and "ns" not in cmd.lower():
            # `lf t55xx dump` / `hf mf dump` only write files when every block
            # was read; otherwise the client stays silent.
            self.notify(
                "Клиент не сохранил дамп: не удалось прочитать все блоки. "
                "Результат чтения можно сохранить кнопкой «Сохранить дамп».",
                error=True,
            )
        if not is_read_command(cmd):
            return
        result = make_result(cmd, output, port=self.session.port)
        if not (result.info.found or result.ident or result.info.kind):
            return
        self.last_read = result
        self.last_card = result.info
        for page in self.pages.values():
            handler = getattr(page, "on_last_read", None)
            if handler is not None:
                try:
                    handler(result)
                except Exception:
                    pass
        if self.settings.auto_save_dump and self._should_auto_save(result):
            self.save_last_dump()

    def _should_auto_save(self, result: ReadResult) -> bool:
        key = f"{result.band}|{result.info.kind}|{result.ident}"
        now = time.time()
        last = self._auto_saved.get(key, 0.0)
        if now - last < 30:
            return False
        self._auto_saved[key] = now
        return True

    def save_last_dump(self, force: bool = False) -> Path | None:
        result = self.last_read
        if result is None:
            if force:
                self.notify("Сначала прочитайте метку", error=True)
            return None
        try:
            paths = save_read_dump(
                result, self.settings.dump_dir, when=time.time() if force else None
            )
        except Exception as exc:
            self.notify(f"Не удалось сохранить дамп: {exc}", error=True)
            return None
        self.notify("Дамп сохранён: " + paths[0].name)
        page = self.pages.get("dumps")
        if page is not None:
            try:
                page.refresh()
            except Exception:
                pass
        for page in self.pages.values():
            handler = getattr(page, "on_last_read", None)
            if handler is not None:
                try:
                    handler(result)
                except Exception:
                    pass
        return paths[0]

    # ------------------------------------------------------------------ helpers
    def notify(self, text: str, error: bool = False) -> None:
        try:
            self.toast.configure(
                text=text,
                bg=theme.RED_DARK if error else theme.SURFACE3,
                fg="#ffc2ca" if error else theme.TEXT,
            )
            self.toast.place(relx=1.0, rely=1.0, x=-22, y=-18, anchor="se")
            self.toast.lift()
        except tk.TclError:
            return
        if self._toast_after:
            try:
                self.root.after_cancel(self._toast_after)
            except tk.TclError:
                pass
        self._toast_after = self.root.after(4200, self._hide_toast)

    def _hide_toast(self) -> None:
        self._toast_after = None
        try:
            self.toast.place_forget()
        except tk.TclError:
            pass

    def error(self, title: str, message: str) -> None:
        title = i18n.tr(title)
        message = i18n.tr(message)
        self.notify(title + ": " + message.splitlines()[0], error=True)
        messagebox.showerror(title, message, parent=self.root)

    def set_last_card(self, info: CardInfo) -> None:
        self.last_card = info
        page = self.pages.get("dashboard")
        if page is not None:
            page.on_show()

    def scan(self, mode: str) -> None:
        self.show_page("scanner")
        page = self.pages.get("scanner")
        if page is not None:
            page.start(mode)

    def insert_console(self, text: str) -> None:
        page = self.pages.get("console")
        if page is not None:
            self.show_page("console")
            page.insert(text)

    def complete_command(self, prefix: str) -> list[str]:
        prefix = prefix.strip().lower()
        if not prefix:
            return []
        return [
            c["cmd"] for c in self.catalog.commands
            if c["cmd"].lower().startswith(prefix)
        ][:200]

    def open_dump_dir(self) -> None:
        folder = Path(self.settings.dump_dir)
        folder.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.Popen(["explorer", str(folder)])
        except Exception as exc:
            self.error("Не удалось открыть папку", str(exc))

    def apply_settings(self) -> None:
        self.refresh_detection()
        self.ports = self.ports or []
        self._update_port_values()
        try:
            self.dock.set_open(bool(self.settings.log_dock_open))
        except Exception:
            pass
        if getattr(self, "_applied_language", None) != self.settings.language:
            self._applied_language = self.settings.language
            self.apply_language()
        for page in self.pages.values():
            try:
                page.on_settings_changed()
            except Exception:
                pass
        if self.session.running and self.settings.port and self.settings.port != self.session.port:
            self.notify("Порт изменён — перезапустите подключение")

    # ----------------------------------------------------------------- shortcuts
    def _bind_shortcuts(self) -> None:
        order = [k for _s, items in NAV_SECTIONS for k, _i, _l in items]
        for idx, key in enumerate(order[:9], start=1):
            self.root.bind(f"<Control-Key-{idx}>", lambda _e, k=key: self.show_page(k))
        self.root.bind("<Control-Key-0>", lambda _e: self.show_page(order[9] if len(order) > 9 else "settings"))
        self.root.bind("<Control-k>", lambda _e: self._focus_commands())
        self.root.bind("<Control-r>", lambda _e: self.restart_client())
        self.root.bind("<F5>", lambda _e: self._refresh_current())
        self.root.bind("<Escape>", lambda _e: self._hide_toast())
        self.root.bind("<Control-f>", lambda _e: self._focus_filter())

    def _focus_commands(self) -> None:
        self.show_page("commands")
        page = self.pages.get("commands")
        if page is not None:
            page.focus_search()

    def _focus_filter(self) -> None:
        page = self.pages.get(self.current_page)
        if page is not None and hasattr(page, "focus_filter"):
            page.focus_filter()
        elif page is not None and hasattr(page, "focus_search"):
            page.focus_search()

    def _refresh_current(self) -> None:
        page = self.pages.get(self.current_page)
        if page is not None:
            page.on_show()
        self.refresh_ports_async()

    # --------------------------------------------------------------------- close
    def on_close(self) -> None:
        if not self._closing:
            if self.session.busy:
                if not messagebox.askyesno(
                    i18n.tr("Выход"),
                    i18n.tr(
                        "Команда ещё выполняется. Всё равно закрыть программу?"
                    ),
                    parent=self.root,
                ):
                    return
            self._closing = True
            try:
                self.settings.window_geometry = self.root.geometry()
                self.settings.save()
            except Exception:
                pass
            try:
                self.session.shutdown()
            except Exception:
                pass
        try:
            self.root.destroy()
        except tk.TclError:
            pass

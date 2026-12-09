"""Guided firmware update: connection → versions → images → flashing → check."""
from __future__ import annotations

import os
import queue
import subprocess
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ... import i18n, parsing
from ...detect import build_env
from .. import theme
from ..console import LogView
from ..widgets import Button, Card, ScrollFrame
from .base import Page

CREATE_NO_WINDOW = 0x08000000


class FirmwarePage(Page):
    key = "firmware"
    title = "Прошивка"
    subtitle = "Обновление firmware и bootrom по шагам — как в инструкции Iceman"

    def build(self) -> None:
        self._queue: "queue.Queue[tuple]" = queue.Queue()
        self._proc: subprocess.Popen | None = None
        self._flashing = False
        self._auto_reconnect = False
        self._percent = 0
        self._started_at = 0.0
        self._info: parsing.DeviceInfo | None = None
        self._flashed = False

        scroll = ScrollFrame(self)
        scroll.pack(fill="both", expand=True)
        body = scroll.body

        self._build_step1(body)
        self._build_step2(body)
        self._build_step3(body)
        self._build_step4(body)

        bar = tk.Frame(self, bg=theme.BG)
        bar.pack(fill="x", pady=(8, 0))
        Button(bar, "Обновить состояние", command=self.refresh, kind="ghost").pack(side="left")
        self.summary = tk.Label(
            bar, text="", bg=theme.BG, fg=theme.MUTED, font=theme.FONTS["small"]
        )
        self.summary.pack(side="left", padx=(12, 0))

    # ------------------------------------------------------------------ steps
    def _step(self, parent: tk.Misc, number: int, title: str, hint: str) -> dict:
        card = Card(parent, "", padx=16, pady=12)
        card.pack(fill="x", pady=(0, 10))
        head = tk.Frame(card.body, bg=theme.SURFACE)
        head.pack(fill="x")
        badge = tk.Label(
            head, text=str(number), bg=theme.SURFACE2, fg=theme.ACCENT,
            font=theme.FONTS["body_bold"], width=3, pady=1,
        )
        badge.pack(side="left", padx=(0, 10))
        tk.Label(
            head, text=title, bg=theme.SURFACE, fg=theme.TEXT,
            font=theme.FONTS["h2"], anchor="w",
        ).pack(side="left")
        status = tk.Label(
            head, text="", bg=theme.SURFACE, fg=theme.MUTED2,
            font=theme.FONTS["small"], anchor="e",
        )
        status.pack(side="right")
        if hint:
            tk.Label(
                card.body, text=hint, bg=theme.SURFACE, fg=theme.MUTED,
                font=theme.FONTS["small"], anchor="w", justify="left", wraplength=980,
            ).pack(fill="x", pady=(6, 0))
        inner = tk.Frame(card.body, bg=theme.SURFACE)
        inner.pack(fill="x", pady=(8, 0))
        return {"card": card, "body": inner, "status": status}

    def _build_step1(self, parent) -> None:
        step = self._step(
            parent, 1, "Подключение устройства",
            "Подключите Proxmark3 по USB. Клиент определит порт сам; прошивка "
            "выполняется тем же клиентом, что лежит в ProxSpace.",
        )
        self.step1 = step
        row = tk.Frame(step["body"], bg=theme.SURFACE)
        row.pack(fill="x")
        self.port_label = tk.Label(
            row, text="Порт: —", bg=theme.SURFACE, fg=theme.MUTED,
            font=theme.FONTS["small"], width=26, anchor="w",
        )
        self.port_label.pack(side="left")
        Button(row, "Подключиться", command=self._connect, kind="primary", small=True).pack(
            side="left", padx=(8, 0)
        )
        Button(row, "Перечитать версию", command=self.refresh_version, kind="ghost", small=True).pack(
            side="left", padx=(8, 0)
        )

    def _build_step2(self, parent) -> None:
        step = self._step(
            parent, 2, "Проверка версий",
            "Сравните версию клиента и прошивки. Если клиент новее устройства, "
            "прошивку нужно обновить — иначе часть команд будет работать некорректно.",
        )
        self.step2 = step
        self.info_labels: dict[str, tk.Label] = {}
        for key, label in (
            ("client", "Клиент"),
            ("firmware", "Прошивка (OS)"),
            ("bootrom", "Bootrom"),
            ("fpga", "FPGA"),
        ):
            row = tk.Frame(step["body"], bg=theme.SURFACE)
            row.pack(fill="x", pady=1)
            tk.Label(
                row, text=label, bg=theme.SURFACE, fg=theme.MUTED,
                font=theme.FONTS["small"], width=16, anchor="w",
            ).pack(side="left")
            value = tk.Label(
                row, text="—", bg=theme.SURFACE, fg=theme.TEXT,
                font=theme.FONTS["mono_small"], anchor="w", justify="left",
            )
            value.pack(side="left", fill="x", expand=True)
            self.info_labels[key] = value
        self.verdict = tk.Label(
            step["body"], text="", bg=theme.SURFACE, fg=theme.MUTED,
            font=theme.FONTS["small"], anchor="w", justify="left", wraplength=960,
        )
        self.verdict.pack(fill="x", pady=(8, 0))

    def _build_step3(self, parent) -> None:
        step = self._step(
            parent, 3, "Образы прошивки",
            "Нужен fullimage.elf (прошивка + bootrom + FPGA) из сборки ProxSpace: "
            "D:\\ProxSpace\\pm3\\armsrc\\obj\\fullimage.elf. Bootrom.elf нужен только "
            "для восстановления загрузчика.",
        )
        self.step3 = step
        self.image_var = tk.StringVar(value=self._default_image("fullimage.elf"))
        self.bootrom_var = tk.StringVar(value=self._default_image("bootrom.elf"))
        self._file_row(step["body"], "fullimage.elf", self.image_var)
        self._file_row(step["body"], "bootrom.elf", self.bootrom_var)
        row = tk.Frame(step["body"], bg=theme.SURFACE)
        row.pack(fill="x", pady=(8, 0))
        Button(row, "Найти автоматически", command=self.detect_images, kind="ghost", small=True).pack(
            side="left"
        )
        self.images_status = tk.Label(
            row, text="", bg=theme.SURFACE, fg=theme.MUTED2,
            font=theme.FONTS["tiny"], anchor="w",
        )
        self.images_status.pack(side="left", padx=(10, 0))

    def _build_step4(self, parent) -> None:
        step = self._step(
            parent, 4, "Прошивка",
            "Запись занимает 1–2 минуты. Не отключайте USB и не закрывайте программу. "
            "После записи устройство перезагрузится и может появиться на другом COM-порту.",
        )
        self.step4 = step
        options = tk.Frame(step["body"], bg=theme.SURFACE)
        options.pack(fill="x")
        self.with_bootrom = tk.BooleanVar(value=False)
        tk.Checkbutton(
            options,
            text="Прошивать bootrom (опасно, --unlock-bootloader)",
            variable=self.with_bootrom,
            bg=theme.SURFACE, fg=theme.TEXT, activebackground=theme.SURFACE,
            activeforeground=theme.TEXT, selectcolor=theme.SURFACE2,
            font=theme.FONTS["small"], bd=0, highlightthickness=0, anchor="w",
        ).pack(anchor="w")
        self.force_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            options,
            text="Игнорировать несовпадение версий (--force)",
            variable=self.force_var,
            bg=theme.SURFACE, fg=theme.TEXT, activebackground=theme.SURFACE,
            activeforeground=theme.TEXT, selectcolor=theme.SURFACE2,
            font=theme.FONTS["small"], bd=0, highlightthickness=0, anchor="w",
        ).pack(anchor="w")

        run = tk.Frame(step["body"], bg=theme.SURFACE)
        run.pack(fill="x", pady=(10, 6))
        self.flash_btn = Button(run, "Прошить устройство", command=self.flash, kind="danger")
        self.flash_btn.pack(side="left")
        self.verify_btn = Button(
            run, "Проверить после прошивки", command=self.verify_after_flash, kind="secondary"
        )
        self.verify_btn.pack(side="left", padx=(8, 0))

        self.progress = ttk.Progressbar(run, mode="determinate", maximum=100, length=260)
        self.progress.pack(side="left", padx=(16, 0))
        self.status = tk.Label(
            run, text="", bg=theme.SURFACE, fg=theme.MUTED, font=theme.FONTS["small"]
        )
        self.status.pack(side="left", padx=(12, 0))

        self.log = LogView(step["body"], height=9, horizontal=True)
        self.log.pack(fill="both", expand=True, pady=(6, 0))

    def _file_row(self, parent: tk.Misc, label: str, var: tk.StringVar) -> None:
        row = tk.Frame(parent, bg=theme.SURFACE)
        row.pack(fill="x", pady=(4, 0))
        tk.Label(
            row, text=label, bg=theme.SURFACE, fg=theme.MUTED,
            font=theme.FONTS["small"], width=16, anchor="w",
        ).pack(side="left")
        ttk.Entry(row, textvariable=var, style="Dark.TEntry", font=theme.FONTS["mono_small"]).pack(
            side="left", fill="x", expand=True, ipady=2
        )
        Button(row, "…", command=lambda: self._browse(var), kind="ghost", small=True, padx=9).pack(
            side="left", padx=(6, 0)
        )

    # --------------------------------------------------------------- helpers
    def _default_image(self, name: str) -> str:
        root = self.app.proxspace_root
        if not root:
            return ""
        sub = "bootrom" if name.startswith("bootrom") else "armsrc"
        cand = Path(root) / "pm3" / sub / "obj" / name
        return str(cand) if cand.is_file() else ""

    def _browse(self, var: tk.StringVar) -> None:
        current = var.get().strip()
        path = filedialog.askopenfilename(
            parent=self,
            title=i18n.tr("Выберите образ прошивки"),
            initialdir=str(Path(current).parent) if current else "",
            filetypes=[
                (i18n.tr("ELF-образы"), "*.elf"),
                (i18n.tr("Все файлы"), "*.*"),
            ],
        )
        if path:
            var.set(path)
            self.refresh()

    def detect_images(self) -> None:
        found = 0
        for name, var in (("fullimage.elf", self.image_var), ("bootrom.elf", self.bootrom_var)):
            path = self._default_image(name)
            if path:
                var.set(path)
                found += 1
        self.images_status.configure(
            text=f"найдено образов: {found}" if found else "образы не найдены — соберите прошивку в ProxSpace"
        )
        self.refresh()

    # ------------------------------------------------------------------ state
    def refresh(self) -> None:
        session = self.app.session
        connected = session.state in ("ready", "busy")
        self.step1["status"].configure(
            text=f"{session.port} · готово" if connected else "нет подключения",
            fg=theme.GREEN if connected else theme.MUTED2,
        )
        self.port_label.configure(
            text=f"Порт: {session.port or '—'}"
        )
        if not connected:
            self.step2["status"].configure(text="нужно подключение", fg=theme.MUTED2)
        elif self._info:
            self.step2["status"].configure(text="версии получены", fg=theme.GREEN)
        else:
            self.step2["status"].configure(text="читаем версию…", fg=theme.YELLOW)

        image = self.image_var.get().strip()
        bootrom = self.bootrom_var.get().strip()
        ok = bool(image and Path(image).is_file())
        self.step3["status"].configure(
            text="образ готов" if ok else "образ не выбран",
            fg=theme.GREEN if ok else theme.RED if image else theme.MUTED2,
        )
        if self._flashing:
            self.step4["status"].configure(text="прошивка…", fg=theme.YELLOW)
        elif self._flashed:
            self.step4["status"].configure(text="прошивка выполнена", fg=theme.GREEN)
        else:
            self.step4["status"].configure(text="готово к запуску", fg=theme.MUTED2)

        can_flash = connected and ok and not self._flashing
        self.flash_btn.set_enabled(can_flash)
        self.verify_btn.set_enabled(connected and not self._flashing)
        parts = [
            i18n.tr("COM6") if connected else i18n.tr("не подключено"),
            i18n.tr("образ найден") if ok else i18n.tr("нет образа"),
            "bootrom: " + i18n.tr("да" if (bootrom and Path(bootrom).is_file()) else "нет"),
        ]
        self.summary.configure(text=" · ".join(parts))

    def _connect(self) -> None:
        if self.app.session.running:
            self.app.disconnect()
        else:
            self.app.connect()

    def refresh_version(self) -> None:
        if not self.app.session.running:
            self.app.notify("Сначала подключитесь к устройству")
            return
        self.app.send("hw version")

    def _update_info(self, output: str) -> None:
        info = parsing.parse_hw_version(output)
        self._info = info
        self.info_labels["client"].configure(text=info.client or "—")
        self.info_labels["firmware"].configure(text=info.os or info.firmware or "—")
        self.info_labels["bootrom"].configure(text=info.bootrom or "—")
        self.info_labels["fpga"].configure(text=" · ".join(info.fpga) or "—")
        self._update_verdict(info)
        self.refresh()

    def _update_verdict(self, info: parsing.DeviceInfo) -> None:
        client = (info.client or "").strip()
        firmware = (info.os or info.firmware or "").strip()
        if not client or not firmware:
            self.verdict.configure(text="Версии не получены.", fg=theme.MUTED)
            return
        if client == firmware:
            self.verdict.configure(
                text="Клиент и прошивка совпадают — обновление не требуется.",
                fg=theme.GREEN,
            )
        elif client > firmware:
            self.verdict.configure(
                text="Клиент новее прошивки — рекомендуется прошить устройство этим образом.",
                fg=theme.YELLOW,
            )
        else:
            self.verdict.configure(
                text="Прошивка новее клиента — обновите клиент в ProxSpace или перепрошейте устройство образом от этого клиента.",
                fg=theme.YELLOW,
            )

    # --------------------------------------------------------------- flashing
    def flash(self) -> None:
        if self._flashing:
            return
        image = self.image_var.get().strip()
        if not image or not Path(image).is_file():
            self.app.error("Не найден образ прошивки", "Укажите существующий файл fullimage.elf.")
            return
        bootrom = self.bootrom_var.get().strip()
        use_bootrom = bool(self.with_bootrom.get())
        if use_bootrom and (not bootrom or not Path(bootrom).is_file()):
            self.app.error("Не найден образ загрузчика", "Укажите файл bootrom.elf.")
            return
        client = self.app.client_path
        if not client or not Path(client).is_file():
            self.app.error("Не найден клиент", "Укажите путь к proxmark3.exe в настройках.")
            return
        port = self.app.current_port()
        if not port:
            self.app.error("Не выбран порт", "Для прошивки нужен COM-порт устройства.")
            return
        files = ([bootrom, image] if use_bootrom else [image])
        warning = i18n.tr(
            "Во время прошивки НЕ отключайте устройство от USB.\n"
            "Процесс занимает 1–2 минуты. При прерывании устройство может перестать\n"
            "определяться и потребует восстановления через bootrom.\n\n"
            "После записи устройство перезагрузится и может сменить COM-порт."
        )
        listing = "\n".join("  • " + os.path.basename(f) for f in files)
        if not messagebox.askyesno(
            i18n.tr("Прошить устройство?"),
            i18n.tr(
                "Порт: {port}\n\nБудут записаны файлы:\n{listing}\n\n"
                "{warning}\n\nПродолжить?"
            ).format(port=port, listing=listing, warning=warning),
            parent=self,
            icon="warning",
        ):
            return
        if self.app.session.running:
            self.app.session.shutdown()
            self.app.update_connection_ui()
        args = [client, port, "--flash"]
        if use_bootrom:
            args.append("--unlock-bootloader")
        for path in files:
            args += ["--image", path]
        if self.force_var.get():
            args.append("--force")
        self._start_process(args)

    def _start_process(self, args: list[str]) -> None:
        self.log.clear()
        self.log.append_system("Запуск: " + subprocess.list2cmdline(args))
        self._flashing = True
        self._flashed = False
        self._auto_reconnect = True
        self._percent = 0
        self._started_at = time.time()
        self.flash_btn.set_enabled(False)
        self.progress.configure(mode="determinate")
        self.progress["value"] = 0
        self.status.configure(text="Прошивка… 0 %", fg=theme.YELLOW)
        self.step4["status"].configure(text="прошивка…", fg=theme.YELLOW)
        env = build_env(self.app.proxspace_root)
        workdir = self.app.settings.workdir
        try:
            self._proc = subprocess.Popen(
                args,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                bufsize=0,
                cwd=workdir,
                env=env,
                creationflags=CREATE_NO_WINDOW,
            )
        except Exception as exc:
            self._finish_flash(-1, str(exc))
            return
        threading.Thread(target=self._reader, args=(self._proc,), daemon=True).start()
        self.after(80, self._poll)

    def _reader(self, proc: subprocess.Popen) -> None:
        assert proc.stdout is not None
        buf = b""
        try:
            while True:
                chunk = os.read(proc.stdout.fileno(), 4096)
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    self._queue.put(("line", line.decode("utf-8", "replace").rstrip("\r")))
                while b"\r" in buf and b"\n" not in buf:
                    line, buf = buf.split(b"\r", 1)
                    if line:
                        self._queue.put(("line", line.decode("utf-8", "replace")))
                if len(buf) > 8192:
                    self._queue.put(("line", buf.decode("utf-8", "replace")))
                    buf = b""
            if buf:
                self._queue.put(("line", buf.decode("utf-8", "replace")))
        except Exception:
            pass
        finally:
            code = proc.wait()
            self._queue.put(("done", code))

    def _poll(self) -> None:
        while True:
            try:
                kind, payload = self._queue.get_nowait()
            except queue.Empty:
                break
            if kind == "line":
                text = str(payload)
                self.log.append_line(text)
                self._track_percent(text)
            elif kind == "done":
                self._finish_flash(int(payload), "")
        if self._flashing:
            elapsed = int(time.time() - self._started_at)
            if self._percent == 0:
                # no percentage in the output: show elapsed time instead
                self.status.configure(text=f"Прошивка… {elapsed} с", fg=theme.YELLOW)
            self.after(100, self._poll)

    def _track_percent(self, text: str) -> None:
        import re

        match = re.search(r"(\d{1,3})\s?%", text)
        if match:
            value = max(0, min(100, int(match.group(1))))
        else:
            match = re.search(r"(\d+)\s*/\s*(\d+)\s*(?:blocks?|блок)", text, re.I)
            if not match:
                return
            total = max(1, int(match.group(2)))
            value = min(100, int(100 * int(match.group(1)) / total))
        if value > self._percent:
            self._percent = value
            self.progress["value"] = value
            self.status.configure(text=f"Прошивка… {value} %", fg=theme.YELLOW)

    def _finish_flash(self, code: int, error: str) -> None:
        self._flashing = False
        self._proc = None
        self.flash_btn.set_enabled(True)
        if error:
            self.status.configure(text="Ошибка запуска", fg=theme.RED)
            self.log.append_system("Ошибка: " + error)
            self.app.error("Не удалось запустить прошивальщик", error)
            self.refresh()
            return
        if code == 0:
            self._flashed = True
            self.progress["value"] = 100
            self.status.configure(text="Прошивка завершена", fg=theme.GREEN)
            self.step4["status"].configure(text="прошивка выполнена", fg=theme.GREEN)
            self.log.append_system("Прошивка завершена успешно. Переподключение…")
            if self._auto_reconnect:
                self._auto_reconnect = False
                self.after(2500, self._reconnect_after_flash)
        else:
            self.progress["value"] = 0
            self.status.configure(text=f"Ошибка (код {code})", fg=theme.RED)
            self.step4["status"].configure(text="ошибка прошивки", fg=theme.RED)
            self.log.append_system(f"Прошивальщик завершился с кодом {code}.")
        self.app.notify("Прошивка завершена" if code == 0 else "Прошивка не удалась")
        self.refresh()

    def _reconnect_after_flash(self) -> None:
        self.app.refresh_ports_async()
        self.after(1200, self.app.connect)

    def verify_after_flash(self) -> None:
        if not self.app.session.running:
            self.app.connect()
            self.after(2500, self.refresh_version)
        else:
            self.refresh_version()
        self.after(4000, self._report_verification)

    def _report_verification(self) -> None:
        info = self._info
        if info is None:
            self.app.notify("Не удалось прочитать версию — проверьте порт", error=True)
            return
        client = (info.client or "").strip()
        firmware = (info.os or info.firmware or "").strip()
        if client and firmware and client == firmware:
            self.app.notify("Прошивка обновлена: версии совпадают")
        else:
            self.app.notify("Версии всё ещё различаются — проверьте образ")

    # ------------------------------------------------------------------ hooks
    def on_session_event(self, kind: str, payload: tuple) -> None:
        if kind == "done" and str(payload[0]).strip().lower().startswith("hw version"):
            self._update_info(payload[1])
        elif kind == "state":
            self.refresh()

    def on_show(self) -> None:
        if not self.image_var.get().strip():
            self.image_var.set(self._default_image("fullimage.elf"))
        if not self.bootrom_var.get().strip():
            self.bootrom_var.set(self._default_image("bootrom.elf"))
        if self.app.session.last_version_output and not self._info:
            self._update_info(self.app.session.last_version_output)
        self.refresh()
        if self.app.session.running and not self._info:
            self.refresh_version()

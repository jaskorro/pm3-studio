"""Saved dump browser with hex viewer."""
from __future__ import annotations

import datetime as _dt
import shutil
import subprocess
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ... import i18n, parsing
from .. import theme
from ..widgets import Button, Card
from .base import Page

DUMP_EXTENSIONS = (".bin", ".json", ".eml", ".txt", ".dic")


def _human_size(n: int) -> str:
    from ... import i18n

    if n < 1024:
        return f"{n} {'B' if i18n.LANG == 'en' else 'Б'}"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} {'KB' if i18n.LANG == 'en' else 'КБ'}"
    return f"{n / (1024 * 1024):.2f} {'MB' if i18n.LANG == 'en' else 'МБ'}"


class DumpsPage(Page):
    key = "dumps"
    title = "Дампы"
    subtitle = "Сохранённые образы карт: просмотр, поиск и запись на карту"

    def build(self) -> None:
        self._paths: list[Path] = []
        self._current: Path | None = None

        bar = tk.Frame(self, bg=theme.BG)
        bar.pack(fill="x", pady=(0, 12))
        Button(bar, "Обновить", command=self.refresh, kind="secondary").pack(side="left")
        Button(bar, "Открыть папку", command=self.open_folder, kind="ghost").pack(
            side="left", padx=(8, 0)
        )
        Button(bar, "Импортировать…", command=self.import_file, kind="ghost").pack(
            side="left", padx=(8, 0)
        )
        self.delete_btn = Button(
            bar, "Удалить выбранные", command=self.delete_selected, kind="danger"
        )
        self.delete_btn.pack(side="left", padx=(8, 0))
        self.delete_btn.set_enabled(False)
        self.count_label = tk.Label(
            bar, text="", bg=theme.BG, fg=theme.MUTED, font=theme.FONTS["small"]
        )
        self.count_label.pack(side="right")

        split = tk.Frame(self, bg=theme.BG)
        split.pack(fill="both", expand=True)
        split.columnconfigure(0, weight=0, minsize=340)
        split.columnconfigure(1, weight=1)
        split.rowconfigure(0, weight=1)

        left = Card(split, "Файлы дампов", padx=12, pady=12)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left.configure(width=400)
        left.grid_propagate(False)
        self.tree = ttk.Treeview(
            left.body,
            columns=("size", "date"),
            show="tree headings",
            style="Dark.Treeview",
            selectmode="extended",
        )
        self.tree.heading("#0", text="Имя")
        self.tree.heading("size", text="Размер")
        self.tree.heading("date", text="Изменён")
        self.tree.column("#0", width=170, stretch=True)
        self.tree.column("size", width=62, anchor="e", stretch=False)
        self.tree.column("date", width=96, anchor="w", stretch=False)
        vsb = ttk.Scrollbar(
            left.body, orient="vertical", command=self.tree.yview, style="Dark.Vertical.TScrollbar"
        )
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Delete>", lambda _e: self.delete_selected())
        self.dir_label = tk.Label(
            left.body,
            text="",
            bg=theme.SURFACE,
            fg=theme.MUTED2,
            font=theme.FONTS["tiny"],
            anchor="w",
            wraplength=280,
        )
        self.dir_label.pack(fill="x", pady=(8, 0), side="bottom")

        right = Card(split, "Содержимое", padx=14, pady=12)
        right.grid(row=0, column=1, sticky="nsew")
        head = tk.Frame(right.body, bg=theme.SURFACE)
        head.pack(fill="x")
        self.file_title = tk.Label(
            head,
            text="Выберите файл",
            bg=theme.SURFACE,
            fg=theme.TEXT,
            font=theme.FONTS["body_bold"],
            anchor="w",
        )
        self.file_title.pack(side="left")
        self.file_meta = tk.Label(
            head,
            text="",
            bg=theme.SURFACE,
            fg=theme.MUTED,
            font=theme.FONTS["small"],
            anchor="w",
        )
        self.file_meta.pack(side="left", padx=(10, 0))

        tools = tk.Frame(right.body, bg=theme.SURFACE)
        tools.pack(fill="x", pady=(8, 6))
        tk.Label(
            tools, text="Найти:", bg=theme.SURFACE, fg=theme.MUTED, font=theme.FONTS["small"]
        ).pack(side="left")
        self.search_var = tk.StringVar()
        search = ttk.Entry(tools, textvariable=self.search_var, style="Dark.TEntry", width=22)
        search.pack(side="left", padx=(6, 6), fill="x", expand=True)
        search.bind("<Return>", lambda _e: self.find_next())
        Button(tools, "Далее", command=self.find_next, kind="ghost", small=True).pack(side="left")

        actions = tk.Frame(right.body, bg=theme.SURFACE)
        actions.pack(fill="x", pady=(0, 6))
        Button(
            actions, "Записать на карту", command=self.restore_to_card, kind="secondary", small=True
        ).pack(side="left")
        Button(
            actions, "Удалить", command=self.delete_selected, kind="danger", small=True
        ).pack(side="right")

        text_wrap = tk.Frame(right.body, bg=theme.CONSOLE_BG, highlightbackground=theme.BORDER,
                             highlightthickness=1)
        text_wrap.pack(fill="both", expand=True)
        self.text = tk.Text(
            text_wrap,
            bg=theme.CONSOLE_BG,
            fg=theme.TEXT,
            font=theme.FONTS["mono_small"],
            bd=0,
            relief="flat",
            wrap="none",
            padx=12,
            pady=10,
            insertbackground=theme.ACCENT,
            state="disabled",
        )
        vsb2 = ttk.Scrollbar(
            text_wrap, orient="vertical", command=self.text.yview, style="Dark.Vertical.TScrollbar"
        )
        hsb = ttk.Scrollbar(
            text_wrap, orient="horizontal", command=self.text.xview, style="Dark.Horizontal.TScrollbar"
        )
        self.text.configure(yscrollcommand=vsb2.set, xscrollcommand=hsb.set)
        self.text.grid(row=0, column=0, sticky="nsew")
        vsb2.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        text_wrap.grid_rowconfigure(0, weight=1)
        text_wrap.grid_columnconfigure(0, weight=1)
        self.text.tag_configure("sector", foreground=theme.ACCENT)
        self.text.tag_configure("trailer", foreground=theme.YELLOW)
        self.text.tag_configure("hit", background=theme.ACCENT, foreground="#111111")

    # ------------------------------------------------------------------ files
    def on_show(self) -> None:
        self.dir_label.configure(text=str(self.app.settings.dump_dir))
        self.refresh()

    def refresh(self) -> None:
        self.tree.delete(*self.tree.get_children())
        self._paths = []
        root = Path(self.app.settings.dump_dir)
        try:
            files = [p for p in root.iterdir() if p.is_file() and p.suffix.lower() in DUMP_EXTENSIONS]
        except Exception:
            files = []
        files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        for p in files:
            try:
                st = p.stat()
            except Exception:
                continue
            self._paths.append(p)
            self.tree.insert(
                "",
                "end",
                iid=str(len(self._paths) - 1),
                text=p.name,
                values=(
                    _human_size(st.st_size),
                    _dt.datetime.fromtimestamp(st.st_mtime).strftime("%d.%m %H:%M"),
                ),
            )
        self.count_label.configure(text=f"Файлов: {len(self._paths)}")
        self.delete_btn.set_enabled(bool(self._paths))
        if self._paths and not self.tree.selection():
            self.tree.selection_set("0")
            self.tree.focus("0")
            self._load(self._paths[0])

    def _on_select(self, _event=None) -> None:
        sel = self.tree.selection()
        self.delete_btn.set_enabled(bool(sel))
        if not sel:
            return
        try:
            path = self._paths[int(sel[0])]
        except (ValueError, IndexError):
            return
        self._load(path)

    def open_folder(self) -> None:
        folder = Path(self.app.settings.dump_dir)
        folder.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.Popen(["explorer", str(folder)])
        except Exception as exc:
            self.app.error("Не удалось открыть папку", str(exc))

    def import_file(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title=i18n.tr("Импортировать дамп"),
            filetypes=[
                (i18n.tr("Дампы"), "*.bin *.json *.eml"),
                (i18n.tr("Все файлы"), "*.*"),
            ],
        )
        if not path:
            return
        target = Path(self.app.settings.dump_dir) / Path(path).name
        try:
            if Path(path).resolve() != target.resolve():
                shutil.copy2(path, target)
        except Exception as exc:
            self.app.error("Не удалось скопировать файл", str(exc))
            return
        self.refresh()
        for i, p in enumerate(self._paths):
            if p.name == target.name:
                self.tree.selection_set(str(i))
                self.tree.see(str(i))
                break

    # ------------------------------------------------------------------- view
    def _load(self, path: Path) -> None:
        self._current = path
        try:
            data = path.read_bytes()
        except Exception as exc:
            self.app.error("Не удалось прочитать файл", str(exc))
            return
        self.file_title.configure(text=path.name)
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        if path.suffix.lower() in (".json", ".eml", ".txt", ".dic"):
            try:
                body = data.decode("utf-8", "replace")
            except Exception:
                body = ""
            if len(body) > 400_000:
                body = body[:400_000] + i18n.tr("\n… файл усечён для просмотра")
            body = body.replace("LF 125 кГц", "LF 125 kHz")
            self.text.insert("1.0", body)
            meta = f"{path.suffix.upper().lstrip('.')} · {_human_size(len(data))}"
        else:
            kind, sectors = parsing.dump_layout(len(data))
            meta = (
                f"{i18n.tr(kind)} · {_human_size(len(data))} · "
                f"{len(sectors)} {i18n.tr('сектор(ов)')}"
            )
            self._insert_structured(data, sectors, kind)
        self.text.configure(state="disabled")
        self.file_meta.configure(text=meta)

    def _insert_structured(self, data: bytes, sectors, kind: str) -> None:
        classic = "MIFARE Classic" in kind
        if not classic:
            for line in parsing.hexdump(data):
                self.text.insert("end", line + "\n")
            return
        block = 16
        for idx, (first, count, typ) in enumerate(sectors):
            label = i18n.tr("Сектор")
            if typ == "4k":
                num = 32 + (first - 128) // 16
            elif typ == "mini":
                num = idx
            else:
                num = first // 4
            start = first * block
            end = min(len(data), start + count * block)
            if start >= len(data):
                break
            blocks = i18n.tr("блоки")
            self.text.insert(
                "end",
                f"\n── {label} {num}  ·  {blocks} {first}–{first + count - 1} ──\n",
                "sector",
            )
            trailer_block = first + count - 1
            for off in range(start, end, block):
                chunk = data[off:off + block]
                hexpart = " ".join(f"{b:02X}" for b in chunk)
                asciipart = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
                line = f"{off // block:03d}  {hexpart:<47}  {asciipart}"
                trailer = off // block == trailer_block
                self.text.insert("end", line + ("   ◂ trailer" if trailer else "") + "\n",
                                 "trailer" if trailer else "")

    def find_next(self) -> None:
        needle = self.search_var.get().strip()
        if not needle or self._current is None:
            return
        self.text.tag_remove("hit", "1.0", "end")
        start = self.text.index("insert")
        pos = self.text.search(needle, start, nocase=True, stopindex="end")
        if not pos:
            pos = self.text.search(needle, "1.0", nocase=True, stopindex="end")
        if not pos:
            self.app.notify("Ничего не найдено")
            return
        end = f"{pos}+{len(needle)}c"
        self.text.tag_add("hit", pos, end)
        self.text.mark_set("insert", end)
        self.text.see(pos)

    # ----------------------------------------------------------------- action
    def delete_selected(self) -> None:
        """Delete every selected dump file after a confirmation."""
        selected = self.tree.selection()
        paths: list[Path] = []
        for iid in selected:
            try:
                path = self._paths[int(iid)]
            except (ValueError, IndexError):
                continue
            if path not in paths:
                paths.append(path)
        if not paths:
            self.app.notify("Выберите дамп в списке")
            return
        names = "\n".join("  • " + p.name for p in paths[:12])
        if len(paths) > 12:
            names += "\n  " + i18n.tr("… и ещё {count}").format(
                count=len(paths) - 12
            )
        question = (
            i18n.tr(
                "Удалить «{name}» без возможности восстановления?"
            ).format(name=paths[0].name)
            if len(paths) == 1
            else i18n.tr(
                "Удалить {count} файлов без возможности восстановления?\n\n"
                "{names}"
            ).format(count=len(paths), names=names)
        )
        if not messagebox.askyesno(
            i18n.tr("Удаление дампов"), question, parent=self
        ):
            return
        removed, errors = 0, []
        for path in paths:
            try:
                path.unlink()
                removed += 1
            except Exception as exc:
                errors.append(f"{path.name}: {exc}")
        if self._current in paths:
            self._current = None
            self.text.configure(state="normal")
            self.text.delete("1.0", "end")
            self.text.configure(state="disabled")
            self.file_title.configure(text="Выберите файл")
            self.file_meta.configure(text="")
        self.refresh()
        if errors:
            self.app.error("Не удалось удалить часть файлов", "\n".join(errors))
        else:
            self.app.notify(f"Удалено файлов: {removed}")

    def restore_to_card(self) -> None:
        path = self._current
        if not path:
            self.app.notify("Сначала выберите файл дампа")
            return
        self.app.show_page("mifare")
        page = self.app.pages.get("mifare")
        if page is not None and hasattr(page, "prefill_restore"):
            page.prefill_restore(str(path))
            self.app.notify("Дамп подставлен в форму «Записать дамп на карту»")
        else:
            self.app.notify(str(path))

    def on_session_event(self, kind: str, payload: tuple) -> None:
        if kind == "done":
            # Dumps are usually produced by commands: refresh lazily.
            pass

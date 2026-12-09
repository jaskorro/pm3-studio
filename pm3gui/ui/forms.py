"""Widgets which turn a :class:`~pm3gui.workflows.Workflow` into a live form."""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

from .. import i18n
from .. import workflows as wfmod
from . import theme
from .widgets import Button


def field_values(card: "WorkflowCard") -> dict[str, Any]:
    """Read the current values out of a card's widgets."""
    out: dict[str, Any] = {}
    for f in card.wf.fields:
        var = card.vars[f.key]
        raw = var.get()
        if f.kind == "combo":
            labels, mapping = card.combo_maps[f.key]
            out[f.key] = mapping.get(str(raw), "")
        elif f.kind == "check":
            out[f.key] = bool(raw)
        elif f.kind == "int":
            out[f.key] = str(raw).strip()
        else:
            out[f.key] = str(raw).strip()
    return out


class WorkflowCard(tk.Frame):
    """A card describing one workflow, with inline parameter fields."""

    def __init__(
        self,
        parent: tk.Misc,
        app,
        wf: wfmod.Workflow,
        expanded: bool = False,
        on_run: "callable | None" = None,
    ) -> None:
        super().__init__(
            parent,
            bg=theme.SURFACE,
            highlightbackground=theme.BORDER,
            highlightthickness=1,
        )
        self.app = app
        self.wf = wf
        self.on_run = on_run
        self.vars: dict[str, tk.Variable] = {}
        self.combo_maps: dict[str, tuple[list[str], dict[str, str]]] = {}
        self._combos: dict[str, ttk.Combobox] = {}
        self._entries: dict[str, ttk.Entry] = {}
        self._expanded = expanded or not wf.fields

        pad = tk.Frame(self, bg=theme.SURFACE)
        pad.pack(fill="x", padx=14, pady=(11, 12))
        self._pad = pad

        head = tk.Frame(pad, bg=theme.SURFACE)
        head.pack(fill="x")
        self.run_btn = Button(
            head,
            "Выполнить",
            command=self.run,
            kind="primary",
            small=True,
            width=11,
        )
        self.run_btn.pack(side="right", padx=(8, 0))
        if wf.fields:
            self.toggle_btn = Button(
                head,
                "Параметры ▾",
                command=self.toggle,
                kind="ghost",
                small=True,
            )
            self.toggle_btn.pack(side="right")

        title_row = tk.Frame(head, bg=theme.SURFACE)
        title_row.pack(side="left", fill="x", expand=True)
        tk.Label(
            title_row,
            text=wf.title,
            bg=theme.SURFACE,
            fg=theme.TEXT,
            font=theme.FONTS["body_bold"],
            anchor="w",
        ).pack(side="left")
        if wf.interactive:
            tk.Label(
                title_row,
                text="длительная",
                bg=theme.BLUE_DARK,
                fg=theme.BLUE,
                font=theme.FONTS["tiny"],
                padx=7,
                pady=1,
            ).pack(side="left", padx=(8, 0))
        if wf.danger:
            tk.Label(
                title_row,
                text="осторожно",
                bg=theme.RED_DARK,
                fg="#ff95a3",
                font=theme.FONTS["tiny"],
                padx=7,
                pady=1,
            ).pack(side="left", padx=(8, 0))

        if wf.desc:
            tk.Label(
                pad,
                text=wf.desc,
                bg=theme.SURFACE,
                fg=theme.MUTED,
                font=theme.FONTS["small"],
                anchor="w",
                justify="left",
                wraplength=760,
            ).pack(fill="x", pady=(4, 0))

        self.body = tk.Frame(pad, bg=theme.SURFACE)
        if self._expanded:
            self.body.pack(fill="x", pady=(9, 0))
        self._build_fields()

        if not self._expanded:
            self.toggle_btn.configure(text="Параметры ▸")

        self.preview = tk.Label(
            pad,
            text="",
            bg=theme.SURFACE,
            fg=theme.MUTED2,
            font=theme.FONTS["mono_small"],
            anchor="w",
            justify="left",
            wraplength=760,
        )
        self.preview.pack(fill="x", pady=(8, 0))
        self.error = tk.Label(
            pad,
            text="",
            bg=theme.SURFACE,
            fg=theme.RED,
            font=theme.FONTS["tiny"],
            anchor="w",
            justify="left",
            wraplength=740,
        )
        self._refresh_preview()

    # ------------------------------------------------------------------ fields
    def _build_fields(self) -> None:
        if not self.wf.fields:
            return
        grid = tk.Frame(self.body, bg=theme.SURFACE)
        grid.pack(fill="x")
        grid.columnconfigure(1, weight=1)
        for row, f in enumerate(self.wf.fields):
            label = tk.Label(
                grid,
                text=f.label + (" *" if f.required else ""),
                bg=theme.SURFACE,
                fg=theme.TEXT if f.required else theme.MUTED,
                font=theme.FONTS["small"],
                anchor="w",
            )
            label.grid(row=row * 2, column=0, sticky="w", padx=(0, 14), pady=(4, 0))
            self._add_widget(grid, f, row)

    def _add_widget(self, grid: tk.Frame, f: wfmod.Field, row: int) -> None:
        bg = theme.SURFACE
        if f.kind == "check":
            var = tk.BooleanVar(value=bool(f.default))
            self.vars[f.key] = var
            cb = tk.Checkbutton(
                grid,
                text="включено",
                variable=var,
                bg=bg,
                fg=theme.TEXT,
                activebackground=bg,
                activeforeground=theme.TEXT,
                selectcolor=theme.SURFACE2,
                font=theme.FONTS["small"],
                bd=0,
                highlightthickness=0,
                anchor="w",
                command=self._refresh_preview,
            )
            cb.grid(row=row * 2, column=1, sticky="w", pady=(4, 0))
            self._hint(grid, f, row)
            return

        if f.kind == "combo":
            labels = [i18n.tr(label) for label, _ in f.options]
            mapping = {i18n.tr(label): value for label, value in f.options}
            current = ""
            for label, value in f.options:
                if value == (f.default or ""):
                    current = i18n.tr(label)
                    break
            var = tk.StringVar(value=current)
            self.vars[f.key] = var
            self.combo_maps[f.key] = (labels, mapping)
            combo = ttk.Combobox(
                grid,
                textvariable=var,
                values=labels,
                state="readonly",
                style="Dark.TCombobox",
                font=theme.FONTS["body"],
            )
            combo.grid(row=row * 2, column=1, sticky="ew" if f.width > 30 else "w", pady=(4, 0))
            if f.width <= 30:
                combo.configure(width=f.width)
            combo.bind("<<ComboboxSelected>>", lambda _e: self._refresh_preview())
            self._combos[f.key] = combo
            self._hint(grid, f, row)
            return

        # entries / file pickers
        row_frame = tk.Frame(grid, bg=bg)
        row_frame.grid(row=row * 2, column=1, sticky="ew", pady=(4, 0))
        var = tk.StringVar(value=str(f.resolved_default(self.app.settings.dump_dir)))
        self.vars[f.key] = var
        entry = ttk.Entry(
            row_frame,
            textvariable=var,
            style="Dark.TEntry",
            font=theme.FONTS["mono"] if f.kind == "hex" else theme.FONTS["body"],
        )
        entry.pack(side="left", fill="x", expand=True)
        self._entries[f.key] = entry
        if f.kind in ("savefile", "openfile", "dir"):
            Button(
                row_frame,
                "…",
                command=lambda: self._browse(f),
                kind="ghost",
                small=True,
                padx=10,
            ).pack(side="left", padx=(6, 0))
        if f.kind == "hex":
            entry.bind("<KeyRelease>", lambda _e: self._refresh_preview())
        else:
            var.trace_add("write", lambda *_a: self._refresh_preview())
        self._hint(grid, f, row)

    def _hint(self, grid: tk.Frame, f: wfmod.Field, row: int) -> None:
        text = f.hint or f.placeholder
        if not text:
            return
        tk.Label(
            grid,
            text=text,
            bg=theme.SURFACE,
            fg=theme.MUTED2,
            font=theme.FONTS["tiny"],
            anchor="w",
            justify="left",
            wraplength=640,
        ).grid(row=row * 2 + 1, column=1, sticky="w", pady=(1, 0))

    def _browse(self, f: wfmod.Field) -> None:
        current = str(self.vars[f.key].get()).strip()
        initial = Path(current).parent if current else Path(self.app.settings.dump_dir)
        try:
            initial.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        if f.kind == "savefile":
            path = filedialog.asksaveasfilename(
                parent=self,
                title=i18n.tr(f.label),
                initialdir=str(initial),
                initialfile=Path(current).name if current else "",
                defaultextension=".bin",
                filetypes=[
                    (i18n.tr("Дампы Proxmark3"), "*.bin *.json *.eml"),
                    ("BIN", "*.bin"),
                    ("JSON", "*.json"),
                    (i18n.tr("Все файлы"), "*.*"),
                ],
            )
        else:
            path = filedialog.askopenfilename(
                parent=self,
                title=i18n.tr(f.label),
                initialdir=str(initial),
                filetypes=[
                    (i18n.tr("Дампы Proxmark3"), "*.bin *.json *.eml"),
                    (i18n.tr("Словари ключей"), "*.dic *.txt"),
                    (i18n.tr("Все файлы"), "*.*"),
                ],
            )
        if path:
            self.vars[f.key].set(path)
            self._refresh_preview()

    # ------------------------------------------------------------------ state
    def apply_language(self) -> None:
        """Rebuild combo labels/maps after the interface language changed."""
        for f in self.wf.fields:
            if f.kind != "combo":
                continue
            old_map = self.combo_maps.get(f.key, ([], {}))[1]
            selected = old_map.get(str(self.vars[f.key].get()))
            labels = [i18n.tr(label) for label, _ in f.options]
            mapping = {i18n.tr(label): value for label, value in f.options}
            self.combo_maps[f.key] = (labels, mapping)
            combo = self._combos.get(f.key)
            if combo is not None:
                combo.configure(values=labels)
            current = next(
                (i18n.tr(label) for label, value in f.options if value == selected),
                labels[0] if labels else "",
            )
            self.vars[f.key].set(current)
        self._refresh_preview()

    def toggle(self) -> None:
        self._expanded = not self._expanded
        if self._expanded:
            self.body.pack(fill="x", pady=(9, 0))
            self.toggle_btn.configure(text="Параметры ▾")
        else:
            self.body.pack_forget()
            self.toggle_btn.configure(text="Параметры ▸")

    def values(self) -> dict[str, Any]:
        return field_values(self)

    def command(self) -> str:
        return self.wf.render(self.values())

    def _refresh_preview(self, *_args) -> None:
        try:
            cmd = self.command()
        except Exception:
            cmd = ""
        self.preview.configure(text="$ " + cmd if cmd else "")

    def _set_error(self, text: str) -> None:
        self.error.configure(text=text)
        if text:
            self.error.pack(fill="x", pady=(5, 0))
        else:
            self.error.pack_forget()

    # ------------------------------------------------------------------- run
    def run(self) -> None:
        values = self.values()
        problem = self.wf.validate(values)
        if problem:
            self._set_error(problem)
            if not self._expanded:
                self.toggle()
            return
        cmd = self.wf.render(values)
        if not cmd:
            self._set_error(i18n.tr("Пустая команда"))
            return
        if self.wf.danger and self.app.settings.confirm_dangerous:
            note = self.wf.note or self.wf.desc or ""
            if not messagebox.askyesno(
                i18n.tr("Подтвердите действие"),
                i18n.tr(
                    "{title}\n\n{note}\n\nБудет выполнена команда:\n{cmd}\n\nПродолжить?"
                ).format(
                    title=i18n.tr(self.wf.title),
                    note=i18n.tr(note),
                    cmd=cmd,
                ),
                parent=self,
            ):
                return
        self._set_error("")
        if not self.app.send(cmd):
            return
        if self.wf.interactive:
            self.app.notify(
                i18n.tr(
                    "«{title}» запущено. Нажмите «Стоп» в шапке, чтобы остановить."
                ).format(title=i18n.tr(self.wf.title))
            )


class QuickAction(tk.Frame):
    """Compact one-line action used in side lists."""

    def __init__(
        self,
        parent: tk.Misc,
        app,
        wf: wfmod.Workflow,
        on_run: "callable | None" = None,
    ) -> None:
        super().__init__(parent, bg=theme.SURFACE2)
        self.app = app
        self.wf = wf
        self.on_run = on_run
        self.columnconfigure(0, weight=1)
        tk.Label(
            self,
            text=wf.title,
            bg=theme.SURFACE2,
            fg=theme.TEXT,
            font=theme.FONTS["body"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=(12, 8), pady=8)
        Button(self, "▶", command=self.run, kind="ghost", small=True, padx=9).grid(
            row=0, column=1, padx=(0, 6), pady=4
        )

    def run(self) -> None:
        if self.on_run:
            self.on_run(self.wf)
            return
        if self.wf.danger and self.app.settings.confirm_dangerous:
            if not messagebox.askyesno(
                i18n.tr("Подтвердите действие"),
                i18n.tr("{title}\n\n{note}").format(
                    title=i18n.tr(self.wf.title),
                    note=i18n.tr(self.wf.note or self.wf.desc),
                ),
                parent=self,
            ):
                return
        self.app.send(self.wf.template)

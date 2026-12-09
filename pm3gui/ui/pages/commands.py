"""Searchable browser over the complete Proxmark3 command catalogue."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ... import i18n
from ...catalog import GENERIC_ROOTS, category_label, get_catalog
from .. import theme
from ..widgets import Button, Card
from .base import Page

MAX_HELP_CHARS = 20000


class CommandsPage(Page):
    key = "commands"
    title = "Все команды"
    subtitle = "Полный справочник клиента Proxmark3 с поиском и описаниями"

    def build(self) -> None:
        self.catalog = get_catalog()
        self._items: list[dict] = []
        self._current: dict | None = None
        self._ready = False

        self.columnconfigure(0, minsize=250)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        left = Card(self, "Категории", padx=10, pady=10)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.cat_tree = ttk.Treeview(
            left.body, show="tree", style="Dark.Treeview", selectmode="browse"
        )
        vsb = ttk.Scrollbar(
            left.body, orient="vertical", command=self.cat_tree.yview,
            style="Dark.Vertical.TScrollbar",
        )
        self.cat_tree.configure(yscrollcommand=vsb.set)
        self.cat_tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.cat_tree.bind("<<TreeviewSelect>>", self._on_category)
        self._build_categories()

        right = tk.Frame(self, bg=theme.BG)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(1, weight=2)
        right.rowconfigure(2, weight=3)
        right.columnconfigure(0, weight=1)

        searchbar = tk.Frame(right, bg=theme.BG)
        searchbar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        box = tk.Frame(searchbar, bg=theme.SURFACE2, highlightbackground=theme.BORDER, highlightthickness=1)
        box.pack(side="left", fill="x", expand=True)
        tk.Label(
            box, text="ПОИСК", bg=theme.SURFACE2, fg=theme.MUTED2, font=theme.FONTS["tiny"]
        ).pack(side="left", padx=(10, 6))
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(box, textvariable=self.search_var, style="Dark.TEntry")
        self.search_entry.pack(side="left", fill="x", expand=True, pady=4, padx=(0, 4))
        self.search_var.trace_add("write", lambda *_a: self._apply_search())
        self.search_entry.bind("<Escape>", lambda _e: self.search_var.set(""))
        Button(searchbar, "Сбросить", command=self._reset, kind="ghost", small=True).pack(
            side="left", padx=(8, 0)
        )
        self.count_label = tk.Label(
            searchbar, text="", bg=theme.BG, fg=theme.MUTED, font=theme.FONTS["small"]
        )
        self.count_label.pack(side="right")

        listcard = Card(right, "Команды", padx=10, pady=10)
        listcard.grid(row=1, column=0, sticky="nsew", pady=(0, 8))
        self.cmd_tree = ttk.Treeview(
            listcard.body,
            columns=("desc",),
            show="tree headings",
            style="Dark.Treeview",
            selectmode="browse",
        )
        self.cmd_tree.heading("#0", text="Команда")
        self.cmd_tree.heading("desc", text="Описание")
        self.cmd_tree.column("#0", width=280, stretch=False)
        self.cmd_tree.column("desc", width=520, stretch=True)
        vsb2 = ttk.Scrollbar(
            listcard.body, orient="vertical", command=self.cmd_tree.yview,
            style="Dark.Vertical.TScrollbar",
        )
        self.cmd_tree.configure(yscrollcommand=vsb2.set)
        self.cmd_tree.pack(side="left", fill="both", expand=True)
        vsb2.pack(side="right", fill="y")
        self.cmd_tree.bind("<<TreeviewSelect>>", self._on_command)
        self.cmd_tree.bind("<Double-Button-1>", lambda _e: self._insert_console())

        detail = Card(right, "Описание и запуск", padx=12, pady=10)
        detail.grid(row=2, column=0, sticky="nsew")
        self.help_text = tk.Text(
            detail.body,
            bg=theme.CONSOLE_BG,
            fg=theme.TEXT,
            font=theme.FONTS["mono_small"],
            bd=0,
            relief="flat",
            wrap="none",
            padx=10,
            pady=8,
            height=9,
            state="disabled",
        )
        hsb = ttk.Scrollbar(
            detail.body, orient="horizontal", command=self.help_text.xview,
            style="Dark.Horizontal.TScrollbar",
        )
        self.help_text.configure(xscrollcommand=hsb.set)
        self.help_text.pack(fill="both", expand=True)
        hsb.pack(fill="x")

        runbar = tk.Frame(detail.body, bg=theme.SURFACE)
        runbar.pack(fill="x", pady=(8, 0))
        tk.Label(
            runbar, text="pm3 ›", bg=theme.SURFACE, fg=theme.ACCENT,
            font=theme.FONTS["mono_bold"],
        ).pack(side="left", padx=(0, 6))
        self.cmd_var = tk.StringVar()
        entry = ttk.Entry(runbar, textvariable=self.cmd_var, style="Dark.TEntry",
                          font=theme.FONTS["mono"])
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", lambda _e: self._run())
        Button(runbar, "Выполнить", command=self._run, kind="primary", small=True).pack(
            side="left", padx=(8, 0)
        )
        Button(runbar, "В консоль", command=self._insert_console, kind="ghost", small=True).pack(
            side="left", padx=(6, 0)
        )
        self.fav_btn = Button(runbar, "☆", command=self._toggle_favorite, kind="ghost", small=True,
                              padx=9)
        self.fav_btn.pack(side="left", padx=(6, 0))
        self.offline_note = tk.Label(
            detail.body, text="", bg=theme.SURFACE, fg=theme.MUTED2,
            font=theme.FONTS["tiny"], anchor="w",
        )
        self.offline_note.pack(fill="x", pady=(5, 0))

        self._fill_commands(self.catalog.commands)
        if self._items:
            self.cmd_tree.selection_set("0")
            self.cmd_tree.focus("0")
            self._on_command()
        # Only now accept category selections: selecting a node while building
        # would fire <<TreeviewSelect>> after this method returns and wipe the
        # initial command list.
        self._ready = True

    # ------------------------------------------------------------- categories
    def _build_categories(self) -> None:
        tree = self.cat_tree
        tree.delete(*tree.get_children())
        fav = self.app.settings.favorites
        tree.insert("", "end", iid="__fav__",
                    text=f"★ {i18n.tr('Избранное')} · {len(fav)}", open=False)
        for root in self.catalog.categories():
            self._insert_category("", root)

    def _insert_category(self, parent: str, node: dict) -> None:
        iid = node["key"]
        if self.cat_tree.exists(iid):
            return
        self.cat_tree.insert(
            parent,
            "end",
            iid=iid,
            text=f'{i18n.tr(node["label"])}  · {node["count"]}',
            open=False,
        )
        for child in node.get("children", []):
            self._insert_category(iid, child)

    def _on_category(self, _event=None) -> None:
        if not getattr(self, "_ready", True):
            return
        sel = self.cat_tree.selection()
        if not sel:
            return
        key = sel[0]
        if self.search_var.get().strip():
            self.search_var.set("")
            return
        if key == "__fav__":
            cmds = [self.catalog.get(c) for c in self.app.settings.favorites]
            items = [c for c in cmds if c]
        elif key == "general":
            items = [c for c in self.catalog.commands if c.get("root") in GENERIC_ROOTS]
        else:
            items = [
                c for c in self.catalog.commands
                if c["cmd"] == key or c["cmd"].startswith(key + " ")
            ]
        self._fill_commands(items)

    def _apply_search(self) -> None:
        query = self.search_var.get().strip()
        if not query:
            self._on_category()
            return
        self._fill_commands(self.catalog.search(query, limit=500))

    def _reset(self) -> None:
        self.search_var.set("")
        sel = self.cat_tree.selection()
        if sel:
            self._on_category()

    # ---------------------------------------------------------------- listing
    def _fill_commands(self, items: list[dict]) -> None:
        self._items = items
        self.cmd_tree.delete(*self.cmd_tree.get_children())
        for i, item in enumerate(items):
            self.cmd_tree.insert(
                "",
                "end",
                iid=str(i),
                text=item["cmd"],
                values=(i18n.tr(item.get("description", "")),),
            )
        self.count_label.configure(text=f"Команд: {len(items)}")

    def _on_command(self, _event=None) -> None:
        sel = self.cmd_tree.selection()
        if not sel:
            return
        try:
            item = self._items[int(sel[0])]
        except (ValueError, IndexError):
            return
        self._current = item
        help_text = item.get("help", "")
        if len(help_text) > MAX_HELP_CHARS:
            help_text = help_text[:MAX_HELP_CHARS] + "\n…"
        self.help_text.configure(state="normal")
        self.help_text.delete("1.0", "end")
        self.help_text.insert("1.0", help_text or item.get("description", ""))
        self.help_text.configure(state="disabled")
        if self.cmd_var.get() in ("", None) or self._current is not None:
            self.cmd_var.set(item["cmd"])
        notes = []
        if item.get("offline"):
            notes.append(i18n.tr("Доступна без устройства (офлайн)"))
        notes.append(
            f'{i18n.tr("Раздел")}: {i18n.tr(category_label(item.get("category", "")))}'
        )
        self.offline_note.configure(text="  ·  ".join(notes))
        fav = item["cmd"] in self.app.settings.favorites
        self.fav_btn.set_text("★" if fav else "☆")

    # ----------------------------------------------------------------- actions
    def _run(self) -> None:
        cmd = self.cmd_var.get().strip()
        if not cmd:
            return
        self.app.send(cmd)

    def _insert_console(self) -> None:
        cmd = self.cmd_var.get().strip()
        if not cmd:
            return
        self.app.show_page("console")
        self.app.insert_console(cmd)

    def _toggle_favorite(self) -> None:
        if not self._current:
            return
        cmd = self._current["cmd"]
        favs = self.app.settings.favorites
        if cmd in favs:
            favs.remove(cmd)
            self.fav_btn.set_text("☆")
        else:
            favs.append(cmd)
            self.fav_btn.set_text("★")
        self.app.settings.save()
        self.cat_tree.item("__fav__",
                           text=f"★ {i18n.tr('Избранное')} · {len(favs)}")

    # ------------------------------------------------------------------ hooks
    def focus_search(self) -> None:
        self.search_entry.focus_set()
        self.search_entry.select_range(0, "end")

    def on_show(self) -> None:
        self.cat_tree.item(
            "__fav__",
            text=f"★ {i18n.tr('Избранное')} · {len(self.app.settings.favorites)}",
        )

    def on_settings_changed(self) -> None:
        if not getattr(self, "_ready", False):
            return
        self._build_categories()
        self._on_command()

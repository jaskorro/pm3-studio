"""Generic page that renders a set of workflows grouped into sections."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ... import workflows as wfmod
from .. import theme
from ..dumpbar import DumpBar
from ..forms import WorkflowCard
from ..widgets import Button, ScrollFrame
from .base import Page


class WorkflowPage(Page):
    """Show workflow cards, optionally in several named sections."""

    workflows: list[wfmod.Workflow] = []
    sections: list[tuple[str, str, list[wfmod.Workflow]]] = []
    show_filter = True
    show_dump_bar = True
    intro = ""
    intro_note = ""

    def build(self) -> None:
        header = tk.Frame(self, bg=theme.BG)
        header.pack(fill="x", pady=(0, 10))

        # The filter is packed before the intro so it always keeps its place
        # on the right, even when the intro text is long.
        if self.show_filter:
            box = tk.Frame(header, bg=theme.SURFACE2, highlightbackground=theme.BORDER, highlightthickness=1)
            box.pack(side="right", padx=(12, 0))
            tk.Label(
                box,
                text="ФИЛЬТР",
                bg=theme.SURFACE2,
                fg=theme.MUTED2,
                font=theme.FONTS["tiny"],
            ).pack(side="left", padx=(10, 6))
            self.filter_var = tk.StringVar()
            entry = ttk.Entry(box, textvariable=self.filter_var, style="Dark.TEntry", width=24)
            entry.pack(side="left", pady=4, padx=(0, 4))
            self.filter_var.trace_add("write", lambda *_a: self._apply_filter())
            entry.bind("<Escape>", lambda _e: self.filter_var.set(""))
            self._filter_entry = entry

        if self.intro:
            tk.Label(
                header,
                text=self.intro,
                bg=theme.BG,
                fg=theme.MUTED,
                font=theme.FONTS["small"],
                anchor="w",
                justify="left",
                wraplength=720,
            ).pack(side="left", fill="x", expand=True)

        if self.intro_note:
            tk.Label(
                self,
                text=self.intro_note,
                bg=theme.YELLOW_DARK,
                fg=theme.YELLOW,
                font=theme.FONTS["small"],
                anchor="w",
                justify="left",
                wraplength=1040,
                padx=12,
                pady=7,
            ).pack(fill="x", pady=(0, 10))

        self.scroll = ScrollFrame(self)
        self.scroll.pack(fill="both", expand=True)
        self.body = self.scroll.body

        if self.show_dump_bar:
            self.dumpbar = DumpBar(self, self.app)
            self.dumpbar.pack(fill="x", side="bottom", pady=(8, 0))

        self._cards: list[tuple[WorkflowCard, wfmod.Workflow, tk.Frame]] = []
        self._section_frames: list[tuple[tk.Frame, tk.Frame, list[wfmod.Workflow]]] = []

        sections = self.sections or [("", "", self.workflows)]
        for sec_title, sec_hint, wfs in sections:
            if not wfs:
                continue
            sec = tk.Frame(self.body, bg=theme.BG)
            sec.pack(fill="x", pady=(0, 6))
            if sec_title:
                head = tk.Frame(sec, bg=theme.BG)
                head.pack(fill="x", pady=(6, 6))
                tk.Label(
                    head,
                    text=sec_title,
                    bg=theme.BG,
                    fg=theme.ACCENT,
                    font=theme.FONTS["h2"],
                    anchor="w",
                ).pack(side="left")
                if sec_hint:
                    tk.Label(
                        head,
                        text="  ·  " + sec_hint,
                        bg=theme.BG,
                        fg=theme.MUTED2,
                        font=theme.FONTS["small"],
                        anchor="w",
                    ).pack(side="left")
                tk.Frame(sec, bg=theme.BORDER, height=1).pack(fill="x", pady=(0, 8))
            groups: dict[str, tk.Frame] = {}
            for wf in wfs:
                gname = wf.group or "Действия"
                if gname not in groups:
                    gframe = tk.Frame(sec, bg=theme.BG)
                    gframe.pack(fill="x", pady=(0, 10))
                    glabel = tk.Frame(gframe, bg=theme.BG)
                    glabel.pack(fill="x", pady=(2, 5))
                    tk.Label(
                        glabel,
                        text=gname.upper(),
                        bg=theme.BG,
                        fg=theme.MUTED2,
                        font=theme.FONTS["tiny"],
                        anchor="w",
                    ).pack(side="left")
                    groups[gname] = gframe
                card = WorkflowCard(groups[gname], self.app, wf)
                card.pack(fill="x", pady=(0, 6))
                self._cards.append((card, wf, groups[gname]))
            for gframe in groups.values():
                self._section_frames.append((sec, gframe, wfs))

    # ------------------------------------------------------------------ filter
    def _apply_filter(self) -> None:
        needle = self.filter_var.get().strip().lower() if hasattr(self, "filter_var") else ""
        visible_groups: set[int] = set()
        for card, wf, gframe in self._cards:
            hay = " ".join(
                [wf.title, wf.desc, wf.template, wf.group, wf.note]
                + [f.label for f in wf.fields]
            ).lower()
            match = not needle or all(part in hay for part in needle.split())
            if match:
                if not card.winfo_manager():
                    card.pack(fill="x", pady=(0, 6))
                visible_groups.add(id(gframe))
            else:
                if card.winfo_manager():
                    card.pack_forget()
        for sec, gframe, _wfs in self._section_frames:
            has_child = id(gframe) in visible_groups
            if has_child and not gframe.winfo_manager():
                gframe.pack(fill="x", pady=(0, 10))
            elif not has_child and gframe.winfo_manager():
                gframe.pack_forget()

    def focus_filter(self) -> None:
        if hasattr(self, "_filter_entry"):
            self._filter_entry.focus_set()
            self._filter_entry.select_range(0, "end")

    def card_for(self, wf_id: str):
        for card, wf, _gframe in self._cards:
            if wf.id == wf_id:
                return card
        return None

    def run_workflow(self, wf_id: str) -> None:
        card = self.card_for(wf_id)
        if card is not None:
            card.run()

    # ------------------------------------------------------------------ hooks
    def on_last_read(self, result) -> None:
        if hasattr(self, "dumpbar"):
            self.dumpbar.on_read(result)

    def on_settings_changed(self) -> None:
        for card, _wf, _gframe in self._cards:
            card.apply_language()

    def on_show(self) -> None:
        if hasattr(self, "dumpbar"):
            self.dumpbar.refresh()

"""Reusable Tk widgets for PM3 Studio."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from . import theme


def _bind_recursive(widget: tk.Misc, sequence: str, func: Callable) -> None:
    widget.bind(sequence, func)
    for child in widget.winfo_children():
        _bind_recursive(child, sequence, func)


class Button(tk.Label):
    VARIANTS = {
        "primary": (theme.ACCENT, "#141414", theme.ACCENT_HOVER, theme.ACCENT_HOVER),
        "secondary": (theme.SURFACE2, theme.TEXT, theme.SURFACE3, theme.SURFACE3),
        "ghost": (theme.SURFACE, theme.MUTED, theme.SURFACE2, theme.TEXT),
        "danger": (theme.RED_DARK, "#ff95a3", "#5c1d2a", theme.RED),
        "success": (theme.GREEN_DARK, theme.GREEN, "#14513a", theme.GREEN),
        "warning": (theme.YELLOW_DARK, theme.YELLOW, "#5a4615", theme.YELLOW),
        "outline": (theme.BG, theme.TEXT, theme.SURFACE3, theme.TEXT),
    }

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command: Callable[[], None] | None = None,
        kind: str = "secondary",
        small: bool = False,
        padx: int | None = None,
        pady: int | None = None,
        width: int | None = None,
    ) -> None:
        bg, fg, hover_bg, hover_fg = self.VARIANTS.get(kind, self.VARIANTS["secondary"])
        self._bg, self._fg, self._hover_bg, self._hover_fg = bg, fg, hover_bg, hover_fg
        self._command = command
        self._enabled = True
        super().__init__(
            parent,
            text=text,
            bg=bg,
            fg=fg,
            font=theme.FONTS["button_small" if small else "button"],
            padx=padx if padx is not None else (10 if small else 16),
            pady=pady if pady is not None else (5 if small else 8),
            cursor="hand2",
            bd=0,
            highlightthickness=0,
        )
        if width:
            self.configure(width=width)
        self.bind("<Button-1>", self._on_click)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonRelease-1>", self._on_release)

    def _on_click(self, _event=None) -> None:
        if not self._enabled:
            return
        self.configure(bg=self._hover_bg, fg=self._hover_fg)
        if self._command:
            self._command()

    def _on_release(self, _event=None) -> None:
        if self._enabled:
            self.configure(bg=self._hover_bg, fg=self._hover_fg)

    def _on_enter(self, _event=None) -> None:
        if self._enabled:
            self.configure(bg=self._hover_bg, fg=self._hover_fg)

    def _on_leave(self, _event=None) -> None:
        if self._enabled:
            self.configure(bg=self._bg, fg=self._fg)

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        if enabled:
            self.configure(bg=self._bg, fg=self._fg, cursor="hand2")
        else:
            self.configure(bg=theme.SURFACE, fg=theme.MUTED2, cursor="")

    def set_text(self, text: str) -> None:
        self.configure(text=text)

    def set_kind(self, kind: str) -> None:
        bg, fg, hover_bg, hover_fg = self.VARIANTS.get(kind, self.VARIANTS["secondary"])
        self._bg, self._fg, self._hover_bg, self._hover_fg = bg, fg, hover_bg, hover_fg
        if self._enabled:
            self.configure(bg=bg, fg=fg)


class Card(tk.Frame):
    def __init__(
        self,
        parent: tk.Misc,
        title: str | None = None,
        subtitle: str | None = None,
        padx: int = 18,
        pady: int = 16,
        accent: str | None = None,
    ) -> None:
        super().__init__(
            parent,
            bg=theme.SURFACE,
            highlightbackground=theme.BORDER,
            highlightthickness=1,
            bd=0,
        )
        if accent:
            tk.Frame(self, bg=accent, height=2).pack(fill="x", side="top")
        self.inner = tk.Frame(self, bg=theme.SURFACE)
        self.inner.pack(fill="both", expand=True, padx=padx, pady=pady)
        self.header = tk.Frame(self.inner, bg=theme.SURFACE)
        self.header.pack(fill="x")
        self.title_label = None
        if title:
            self.title_label = tk.Label(
                self.header,
                text=title,
                bg=theme.SURFACE,
                fg=theme.TEXT,
                font=theme.FONTS["h2"],
                anchor="w",
                justify="left",
            )
            self.title_label.pack(side="left")
        if subtitle:
            tk.Label(
                self.inner,
                text=subtitle,
                bg=theme.SURFACE,
                fg=theme.MUTED,
                font=theme.FONTS["small"],
                anchor="w",
                justify="left",
                wraplength=880,
            ).pack(fill="x", pady=(3, 0))
        self.body = tk.Frame(self.inner, bg=theme.SURFACE)
        self.body.pack(fill="both", expand=True, pady=(12, 0) if title else (0, 0))


class Tile(tk.Frame):
    """Clickable quick-action tile."""

    def __init__(
        self,
        parent: tk.Misc,
        icon: str,
        title: str,
        desc: str,
        command: Callable[[], None],
        accent: str = theme.ACCENT,
        command_hint: str = "",
    ) -> None:
        super().__init__(
            parent,
            bg=theme.SURFACE,
            highlightbackground=theme.BORDER,
            highlightthickness=1,
            cursor="hand2",
        )
        self._command = command
        self._bg = theme.SURFACE
        self._hover = theme.SURFACE2
        pad = tk.Frame(self, bg=theme.SURFACE)
        pad.pack(fill="both", expand=True, padx=16, pady=14)
        top = tk.Frame(pad, bg=theme.SURFACE)
        top.pack(fill="x")
        self.icon = tk.Label(top, text=icon, bg=theme.SURFACE, fg=accent, font=theme.FONTS["h1"])
        self.icon.pack(side="left", padx=(0, 10))
        self.title = tk.Label(
            top, text=title, bg=theme.SURFACE, fg=theme.TEXT, font=theme.FONTS["h3"], anchor="w", justify="left"
        )
        self.title.pack(side="left", fill="x", expand=True)
        self.arrow = tk.Label(top, text="›", bg=theme.SURFACE, fg=theme.MUTED, font=theme.FONTS["h1"])
        self.arrow.pack(side="right")
        self.desc = tk.Label(
            pad,
            text=desc,
            bg=theme.SURFACE,
            fg=theme.MUTED,
            font=theme.FONTS["small"],
            anchor="w",
            justify="left",
            wraplength=280,
        )
        self.desc.pack(fill="x", pady=(8, 0))
        if command_hint:
            tk.Label(
                pad,
                text=command_hint,
                bg=theme.SURFACE,
                fg=theme.MUTED2,
                font=theme.FONTS["mono_small"],
                anchor="w",
            ).pack(fill="x", pady=(6, 0))
        for w in (self, pad, top, self.icon, self.title, self.arrow, self.desc):
            w.bind("<Button-1>", self._click)
            w.bind("<Enter>", self._enter)
            w.bind("<Leave>", self._leave)

    def _paint(self, bg: str) -> None:
        def rec(w):
            try:
                w.configure(bg=bg)
            except tk.TclError:
                pass
            for c in w.winfo_children():
                rec(c)

        rec(self)

    def _enter(self, _event=None) -> None:
        self._paint(self._hover)
        self.configure(highlightbackground=theme.ACCENT)

    def _leave(self, _event=None) -> None:
        self._paint(self._bg)
        self.configure(highlightbackground=theme.BORDER)

    def _click(self, _event=None) -> None:
        self._command()


class StatCard(tk.Frame):
    def __init__(self, parent: tk.Misc, label: str, value: str = "—", sub: str = "") -> None:
        super().__init__(
            parent, bg=theme.SURFACE, highlightbackground=theme.BORDER, highlightthickness=1
        )
        pad = tk.Frame(self, bg=theme.SURFACE)
        pad.pack(fill="both", expand=True, padx=16, pady=13)
        self.label = tk.Label(
            pad, text=label.upper(), bg=theme.SURFACE, fg=theme.MUTED2, font=theme.FONTS["tiny"], anchor="w"
        )
        self.label.pack(fill="x")
        self.value = tk.Label(
            pad, text=value, bg=theme.SURFACE, fg=theme.TEXT, font=theme.FONTS["h1"], anchor="w", justify="left"
        )
        self.value.pack(fill="x", pady=(3, 0))
        self.sub = tk.Label(
            pad, text=sub, bg=theme.SURFACE, fg=theme.MUTED, font=theme.FONTS["small"], anchor="w", justify="left"
        )
        self.sub.pack(fill="x")

    def set(self, value: str, sub: str | None = None) -> None:
        self.value.configure(text=value or "—")
        if sub is not None:
            self.sub.configure(text=sub)


class Chip(tk.Label):
    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        fg: str = theme.MUTED,
        bg: str = theme.SURFACE2,
        font: str = "small",
    ) -> None:
        super().__init__(
            parent,
            text=text,
            bg=bg,
            fg=fg,
            font=theme.FONTS[font],
            padx=9,
            pady=3,
            bd=0,
        )


class Dot(tk.Canvas):
    def __init__(self, parent: tk.Misc, color: str = theme.MUTED2, size: int = 10) -> None:
        super().__init__(
            parent, width=size, height=size, bg=parent.cget("bg"), highlightthickness=0, bd=0
        )
        self._size = size
        self._oval = self.create_oval(2, 2, size - 2, size - 2, fill=color, outline="")
        self.set_color(color)

    def set_color(self, color: str) -> None:
        self.itemconfigure(self._oval, fill=color)


class ScrollFrame(tk.Frame):
    """Vertically scrollable container.  Put content into ``.body``."""

    def __init__(self, parent: tk.Misc, bg: str = theme.BG) -> None:
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.scrollbar = ttk.Scrollbar(
            self, orient="vertical", command=self.canvas.yview, style="Dark.Vertical.TScrollbar"
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.body = tk.Frame(self.canvas, bg=bg)
        self._window = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", self._on_body_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<Enter>", self._grab_wheel)
        self.canvas.bind("<Leave>", self._release_wheel)

    def _grab_wheel(self, _event=None) -> None:
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)

    def _release_wheel(self, _event=None) -> None:
        self.canvas.unbind_all("<MouseWheel>")

    def _on_wheel(self, event) -> None:
        if not self.winfo_ismapped():
            return
        step = -1 if event.delta > 0 else 1
        self.canvas.yview_scroll(step * 3, "units")

    def _on_body_configure(self, _event=None) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event) -> None:
        self.canvas.itemconfigure(self._window, width=event.width)

    def scroll_units(self, units: int) -> None:
        if self.winfo_ismapped():
            self.canvas.yview_scroll(units, "units")

    def scroll_to_top(self) -> None:
        self.canvas.yview_moveto(0)


class Divider(tk.Frame):
    def __init__(self, parent: tk.Misc, pady: int = 10) -> None:
        super().__init__(parent, bg=theme.BORDER, height=1)
        self.pack(fill="x", pady=pady)


class NavItem(tk.Frame):
    """Sidebar navigation entry with an active indicator."""

    def __init__(
        self,
        parent: tk.Misc,
        icon: str,
        text: str,
        command: Callable[[], None],
        badge: str = "",
    ) -> None:
        super().__init__(parent, bg=theme.SIDEBAR, cursor="hand2")
        self._command = command
        self._active = False
        self.bar = tk.Frame(self, bg=theme.SIDEBAR, width=3)
        self.bar.pack(side="left", fill="y")
        self.inner = tk.Frame(self, bg=theme.SIDEBAR)
        self.inner.pack(side="left", fill="x", expand=True, padx=(10, 8), pady=5)
        self.icon = tk.Label(
            self.inner,
            text=icon,
            bg=theme.SIDEBAR,
            fg=theme.MUTED,
            font=theme.FONTS["nav"],
            width=2,
            anchor="center",
        )
        self.icon.pack(side="left")
        self.label = tk.Label(
            self.inner,
            text=text,
            bg=theme.SIDEBAR,
            fg=theme.MUTED,
            font=theme.FONTS["nav"],
            anchor="w",
        )
        self.label.pack(side="left", fill="x", expand=True)
        self.badge = None
        if badge:
            self.badge = tk.Label(
                self.inner,
                text=badge,
                bg=theme.SURFACE2,
                fg=theme.MUTED2,
                font=theme.FONTS["tiny"],
                padx=6,
            )
            self.badge.pack(side="right")
        for w in (self, self.inner, self.icon, self.label, self.bar):
            w.bind("<Button-1>", self._click)
            w.bind("<Enter>", self._enter)
            w.bind("<Leave>", self._leave)

    def _paint(self, bg: str, fg: str) -> None:
        for w in (self, self.inner, self.icon, self.label):
            try:
                w.configure(bg=bg)
            except tk.TclError:
                pass
        self.icon.configure(fg=fg)
        self.label.configure(fg=fg)

    def _click(self, _event=None) -> None:
        self._command()

    def _enter(self, _event=None) -> None:
        if not self._active:
            self._paint(theme.SURFACE, theme.TEXT)

    def _leave(self, _event=None) -> None:
        if not self._active:
            self._paint(theme.SIDEBAR, theme.MUTED)

    def set_active(self, active: bool) -> None:
        self._active = active
        if active:
            self._paint(theme.SURFACE2, theme.TEXT)
            self.bar.configure(bg=theme.ACCENT)
            self.icon.configure(fg=theme.ACCENT)
        else:
            self._paint(theme.SIDEBAR, theme.MUTED)
            self.bar.configure(bg=theme.SIDEBAR)


class Tooltip:
    def __init__(self, widget: tk.Misc, text: str, delay: int = 500) -> None:
        self.widget = widget
        self.text = text
        self.delay = delay
        self._after = None
        self._tip: tk.Toplevel | None = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _event=None) -> None:
        self._after = self.widget.after(self.delay, self._show)

    def _show(self) -> None:
        if self._tip or not self.text:
            return
        try:
            x = self.widget.winfo_rootx() + 12
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        except tk.TclError:
            return
        self._tip = tk.Toplevel(self.widget)
        self._tip.wm_overrideredirect(True)
        self._tip.wm_geometry(f"+{x}+{y}")
        frame = tk.Frame(self._tip, bg=theme.SURFACE3, highlightbackground=theme.BORDER, highlightthickness=1)
        frame.pack()
        tk.Label(
            frame,
            text=self.text,
            bg=theme.SURFACE3,
            fg=theme.TEXT,
            font=theme.FONTS["small"],
            padx=10,
            pady=6,
            justify="left",
            wraplength=360,
        ).pack()

    def _hide(self, _event=None) -> None:
        if self._after:
            try:
                self.widget.after_cancel(self._after)
            except tk.TclError:
                pass
            self._after = None
        if self._tip:
            try:
                self._tip.destroy()
            except tk.TclError:
                pass
            self._tip = None


def hline(parent: tk.Misc, color: str = theme.BORDER) -> tk.Frame:
    line = tk.Frame(parent, bg=color, height=1)
    line.pack(fill="x")
    return line


def section_title(parent: tk.Misc, text: str, subtitle: str = "") -> tk.Frame:
    frame = tk.Frame(parent, bg=parent.cget("bg"))
    tk.Label(
        frame, text=text, bg=frame.cget("bg"), fg=theme.TEXT, font=theme.FONTS["h1"], anchor="w"
    ).pack(fill="x")
    if subtitle:
        tk.Label(
            frame,
            text=subtitle,
            bg=frame.cget("bg"),
            fg=theme.MUTED,
            font=theme.FONTS["small"],
            anchor="w",
            justify="left",
            wraplength=980,
        ).pack(fill="x", pady=(2, 0))
    return frame

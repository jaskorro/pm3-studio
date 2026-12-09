"""Dark visual theme and fonts."""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

BG = "#0b0e14"
SIDEBAR = "#0e121a"
SURFACE = "#131926"
SURFACE2 = "#1a2130"
SURFACE3 = "#222b3d"
BORDER = "#263046"
TEXT = "#e9edf5"
MUTED = "#8c97ad"
MUTED2 = "#6b768c"
ACCENT = "#ff7a18"
ACCENT_HOVER = "#ff9548"
ACCENT_DARK = "#5a2c0d"
GREEN = "#3ddc97"
GREEN_DARK = "#0f3a2a"
RED = "#ff5f74"
RED_DARK = "#4a1620"
YELLOW = "#ffc857"
YELLOW_DARK = "#463611"
BLUE = "#5aa9ff"
BLUE_DARK = "#132c4d"
CYAN = "#4fe0d0"
PURPLE = "#b38cff"
CONSOLE_BG = "#080b11"

FONTS: dict[str, tkfont.Font] = {}


def _pick(root: tk.Misc, candidates: list[str], fallback: str) -> str:
    available = set(tkfont.families(root))
    for name in candidates:
        if name in available:
            return name
    return fallback


def init(root: tk.Misc, scale: float = 1.0) -> None:
    global FONTS
    ui = _pick(root, ["Segoe UI Variable Text", "Segoe UI", "Tahoma"], "Segoe UI")
    mono = _pick(root, ["Cascadia Mono", "Consolas", "Courier New"], "Consolas")

    def sz(base: float) -> int:
        return max(7, int(round(base * scale)))

    FONTS = {
        "display": tkfont.Font(root=root, family=ui, size=sz(22), weight="bold"),
        "h1": tkfont.Font(root=root, family=ui, size=sz(17), weight="bold"),
        "h2": tkfont.Font(root=root, family=ui, size=sz(12), weight="bold"),
        "h3": tkfont.Font(root=root, family=ui, size=sz(10), weight="bold"),
        "body": tkfont.Font(root=root, family=ui, size=sz(10)),
        "body_bold": tkfont.Font(root=root, family=ui, size=sz(10), weight="bold"),
        "small": tkfont.Font(root=root, family=ui, size=sz(9)),
        "tiny": tkfont.Font(root=root, family=ui, size=sz(8)),
        "mono": tkfont.Font(root=root, family=mono, size=sz(9)),
        "mono_small": tkfont.Font(root=root, family=mono, size=sz(8)),
        "mono_bold": tkfont.Font(root=root, family=mono, size=sz(9), weight="bold"),
        "nav": tkfont.Font(root=root, family=ui, size=sz(10)),
        "button": tkfont.Font(root=root, family=ui, size=sz(9), weight="bold"),
        "button_small": tkfont.Font(root=root, family=ui, size=sz(8), weight="bold"),
    }
    root.option_add("*Font", FONTS["body"])
    root.option_add("*tearOff", False)

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(
        "Dark.TEntry",
        fieldbackground=SURFACE2,
        foreground=TEXT,
        insertcolor=ACCENT,
        bordercolor=BORDER,
        lightcolor=SURFACE2,
        darkcolor=SURFACE2,
        padding=(8, 6),
        relief="flat",
    )
    style.map(
        "Dark.TEntry",
        bordercolor=[("focus", ACCENT)],
        lightcolor=[("focus", ACCENT)],
        darkcolor=[("focus", ACCENT)],
    )
    style.configure(
        "Dark.TCombobox",
        fieldbackground=SURFACE2,
        background=SURFACE2,
        foreground=TEXT,
        arrowcolor=MUTED,
        bordercolor=BORDER,
        lightcolor=SURFACE2,
        darkcolor=SURFACE2,
        padding=(8, 5),
        relief="flat",
    )
    style.map(
        "Dark.TCombobox",
        fieldbackground=[("readonly", SURFACE2), ("disabled", SURFACE)],
        foreground=[("readonly", TEXT), ("disabled", MUTED2)],
        selectbackground=[("readonly", SURFACE2)],
        selectforeground=[("readonly", TEXT)],
        bordercolor=[("focus", ACCENT)],
        arrowcolor=[("active", ACCENT)],
    )
    style.configure(
        "Dark.Treeview",
        background=SURFACE,
        fieldbackground=SURFACE,
        foreground=TEXT,
        borderwidth=0,
        relief="flat",
        rowheight=max(22, int(26 * scale)),
        font=FONTS["body"],
    )
    style.map(
        "Dark.Treeview",
        background=[("selected", ACCENT_DARK)],
        foreground=[("selected", "#ffffff")],
    )
    style.configure(
        "Dark.Treeview.Heading",
        background=SURFACE2,
        foreground=MUTED,
        relief="flat",
        borderwidth=0,
        padding=(8, 6),
        font=FONTS["small"],
    )
    style.map("Dark.Treeview.Heading", background=[("active", SURFACE3)], foreground=[("active", TEXT)])
    style.configure(
        "Dark.Vertical.TScrollbar",
        background=SURFACE3,
        troughcolor=BG,
        bordercolor=BG,
        arrowcolor=MUTED,
        width=10,
        relief="flat",
    )
    style.map("Dark.Vertical.TScrollbar", background=[("active", "#31405c")])
    style.configure(
        "Dark.Horizontal.TScrollbar",
        background=SURFACE3,
        troughcolor=BG,
        bordercolor=BG,
        arrowcolor=MUTED,
        width=10,
        relief="flat",
    )
    style.configure("Dark.TNotebook", background=BG, borderwidth=0)
    style.configure("Dark.TNotebook.Tab", background=SURFACE, foreground=MUTED, padding=(14, 8))
    style.map("Dark.TNotebook.Tab", background=[("selected", SURFACE2)], foreground=[("selected", TEXT)])

    # ttk.Combobox popdown list colours (Tk option database)
    root.option_add("*TCombobox*Listbox.background", SURFACE2)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
    root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
    root.option_add("*TCombobox*Listbox.font", FONTS["body"])

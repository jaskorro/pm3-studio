"""Base page class shared by every screen."""
from __future__ import annotations

import tkinter as tk

from .. import theme


class Page(tk.Frame):
    """A screen inside the main content area.

    Pages are created once and shown/hidden with ``pack``/``pack_forget``.
    """

    title = ""
    subtitle = ""
    key = ""

    def __init__(self, parent: tk.Misc, app) -> None:
        super().__init__(parent, bg=theme.BG)
        self.app = app
        self.build()

    # ------------------------------------------------------------------ hooks
    def build(self) -> None:  # pragma: no cover - overridden
        raise NotImplementedError

    def on_show(self) -> None:
        pass

    def on_hide(self) -> None:
        pass

    def on_session_event(self, kind: str, payload: tuple) -> None:
        pass

    def on_settings_changed(self) -> None:
        pass


def kv_row(
    parent: tk.Misc,
    label: str,
    value: str = "—",
    font_key: str = "body",
    value_fg: str = theme.TEXT,
    bg: str = theme.SURFACE,
) -> tuple[tk.Label, tk.Label]:
    """One ``label: value`` line; returns both labels for later updates."""
    row = tk.Frame(parent, bg=bg)
    row.pack(fill="x", pady=2)
    key = tk.Label(
        row,
        text=label,
        bg=bg,
        fg=theme.MUTED,
        font=theme.FONTS["small"],
        anchor="w",
        width=18,
    )
    key.pack(side="left", anchor="n")
    val = tk.Label(
        row,
        text=value,
        bg=bg,
        fg=value_fg,
        font=theme.FONTS[font_key],
        anchor="w",
        justify="left",
        wraplength=540,
    )
    val.pack(side="left", fill="x", expand=True)
    return key, val


def set_badge(label: tk.Label, ok: bool) -> None:
    label.configure(
        text="подключено" if ok else "нет связи",
        fg=theme.GREEN if ok else theme.MUTED,
        bg=theme.GREEN_DARK if ok else theme.SURFACE2,
    )

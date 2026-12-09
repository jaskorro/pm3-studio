"""LF (125 kHz) actions."""
from __future__ import annotations

from ...workflows import LF_WORKFLOWS
from .workflow_page import WorkflowPage


class LfPage(WorkflowPage):
    key = "lf"
    title = "LF · 125 кГц"
    subtitle = "Низкочастотные метки: EM4100, HID, Indala, T55xx и другие"
    intro = (
        "Низкочастотные метки требуют более близкого контакта с антенной. "
        "Начните с «Найти LF-метку», чтобы определить протокол."
    )
    show_filter = True
    workflows = LF_WORKFLOWS

"""HF (13.56 MHz) actions."""
from __future__ import annotations

from ...workflows import HF_WORKFLOWS
from .workflow_page import WorkflowPage


class HfPage(WorkflowPage):
    key = "hf"
    title = "HF · 13.56 МГц"
    subtitle = "Чтение, идентификация и работа с высокочастотными метками"
    intro = (
        "Приложите метку к антенне и выберите действие. Красная метка «осторожно» означает "
        "запись или необратимое изменение карты — такие команды требуют подтверждения."
    )
    show_filter = True
    workflows = HF_WORKFLOWS

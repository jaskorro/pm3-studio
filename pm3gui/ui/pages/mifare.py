"""MIFARE Classic and Ultralight / DESFire actions."""
from __future__ import annotations

from ...workflows import MF_WORKFLOWS, UL_WORKFLOWS
from .workflow_page import WorkflowPage


class MifarePage(WorkflowPage):
    key = "mifare"
    title = "MIFARE"
    subtitle = "Ключи, дампы, восстановление, эмуляция и Magic-карты"
    intro = (
        "Для чтения защищённых карт сначала подберите ключи («Autopwn» делает это автоматически), "
        "затем снимайте дамп. Запись и восстановление необратимо меняют карту."
    )
    show_filter = True
    sections = [
        ("MIFARE Classic", "S50 / S70 / Mini", MF_WORKFLOWS),
        ("MIFARE Ultralight · NTAG · DESFire", "NFC-метки и DESFire", UL_WORKFLOWS),
    ]

    def prefill_restore(self, path: str) -> None:
        card = self.card_for("mf_restore")
        if card is None:
            return
        if "file" in card.vars:
            card.vars["file"].set(path)
            card._refresh_preview()
        if not card._expanded:
            card.toggle()

"""Access to the command catalogue generated from ``proxmark3 --fulltext``."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from .config import bundled_path

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


ROOT_LABELS = {
    "hf": "HF · 13.56 МГц",
    "lf": "LF · 125 кГц",
    "hw": "Устройство",
    "data": "Данные и графики",
    "nfc": "NFC / NDEF",
    "trace": "Трассы",
    "script": "Скрипты",
    "emv": "EMV · банковские карты",
    "smart": "Smart card · ISO 7816",
    "piv": "PIV",
    "mqtt": "MQTT",
    "analyse": "Анализ данных",
    "mem": "Память устройства",
    "wiegand": "Wiegand",
    "prefs": "Настройки клиента",
    "usart": "USART",
    "reveng": "CRC / RevEng",
    "auto": "Автоматизация",
    "help": "Справка",
    "clear": "Очистка экрана",
    "hints": "Подсказки",
    "msleep": "Пауза",
    "rem": "Комментарии",
    "quit": "Выход",
    "exit": "Выход",
    "general": "Общие",
}

# Tiny utility commands share one node in the category tree instead of eight
# rows all labelled "Общие".
GENERIC_ROOTS = frozenset({"auto", "help", "clear", "hints", "msleep", "rem", "quit", "exit"})

CATEGORY_LABELS = {
    "hf mf": "MIFARE Classic",
    "hf mfu": "MIFARE Ultralight / NTAG",
    "hf mfdes": "MIFARE DESFire",
    "hf 14a": "ISO 14443-A",
    "hf 14b": "ISO 14443-B",
    "hf 15": "ISO 15693",
    "hf aliro": "Aliro",
    "hf cipurse": "CIPURSE",
    "hf epa": "EPA",
    "hf emrtd": "eMRTD · паспорт",
    "hf felica": "FeliCa",
    "hf fido": "FIDO",
    "hf fudan": "Fudan",
    "hf gallagher": "Gallagher",
    "hf gst": "GST",
    "hf secc": "SECC",
    "hf iclass": "iCLASS / Picopass",
    "hf ict": "ICT",
    "hf jooki": "Jooki",
    "hf ksx6924": "KSX6924",
    "hf legic": "LEGIC",
    "hf lto": "LTO",
    "hf ntag424": "NTAG 424",
    "hf saflok": "Saflok",
    "hf seos": "HID SEOS",
    "hf st25ta": "ST25TA",
    "hf tesla": "Tesla",
    "hf texkom": "Texkom",
    "hf thinfilm": "Thinfilm",
    "hf topaz": "Topaz · NFC Type 1",
    "hf vas": "VAS",
    "hf waveshare": "Waveshare",
    "hf xerox": "Xerox",
    "lf awid": "AWID",
    "lf cotag": "COTAG",
    "lf destron": "Destron",
    "lf em": "EM",
    "lf em 410x": "EM4100",
    "lf em 4x05": "EM4x05",
    "lf em 4x50": "EM4x50",
    "lf em 4x70": "EM4x70",
    "lf fdxb": "FDX-B",
    "lf gallagher": "Gallagher",
    "lf gproxii": "GProx II",
    "lf hid": "HID Prox",
    "lf hitag": "Hitag",
    "lf hitag hts": "Hitag S",
    "lf hitag htu": "Hitag µ",
    "lf idteck": "IDTECK",
    "lf indala": "Indala",
    "lf io": "ioProx",
    "lf jablotron": "Jablotron",
    "lf keri": "Keri",
    "lf motorola": "Motorola",
    "lf nedap": "NEDAP",
    "lf nexwatch": "NexWatch",
    "lf noralsy": "Noralsy",
    "lf pac": "PAC",
    "lf paradox": "Paradox",
    "lf pcf7931": "PCF7931",
    "lf presco": "Presco",
    "lf pyramid": "Pyramid",
    "lf securakey": "SecuraKey",
    "lf ti": "TI",
    "lf t55xx": "T55xx",
    "lf viking": "Viking",
    "lf visa2000": "Visa2000",
    "nfc type1": "NFC Type 1",
    "nfc type2": "NFC Type 2",
    "nfc type4a": "NFC Type 4A",
    "nfc type4b": "NFC Type 4B",
    "nfc mf": "NFC MIFARE Classic",
    "nfc barcode": "NFC Barcode",
    "mem spiffs": "SPIFFS",
    "data": "Данные и графики",
    "trace": "Трассы",
}

ROOT_ORDER = ["hf", "lf", "nfc", "hw", "emv", "smart", "piv", "trace", "data", "script", "analyse", "wiegand", "mem", "mqtt", "usart", "reveng", "prefs"]


def category_label(cat: str) -> str:
    if not cat:
        return "Общие"
    if cat in CATEGORY_LABELS:
        return CATEGORY_LABELS[cat]
    if cat in ROOT_LABELS:
        return ROOT_LABELS[cat]
    pretty = cat.split()[-1]
    return pretty[:1].upper() + pretty[1:]


class CommandCatalog:
    def __init__(self) -> None:
        self.commands: list[dict] = []
        self.by_cmd: dict[str, dict] = {}
        self.version = ""
        self.generated = ""
        self._load()

    def _load(self) -> None:
        path = bundled_path("data", "commands.json")
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception:
            data = {"commands": []}
        self.version = str(data.get("client_version", ""))
        self.generated = str(data.get("generated", ""))
        for item in data.get("commands", []):
            item["help"] = strip_ansi(str(item.get("help", "")))
            item["usage"] = strip_ansi(str(item.get("usage", "")))
            item["description"] = strip_ansi(str(item.get("description", "")))
            self.commands.append(item)
            self.by_cmd[item["cmd"].lower()] = item
        self.commands.sort(key=lambda c: c["cmd"])

    # ---------------------------------------------------------------- lookups
    def get(self, cmd: str) -> dict | None:
        return self.by_cmd.get(" ".join(cmd.lower().split()))

    def help_for(self, cmd: str) -> str:
        base = " ".join(cmd.split())
        while base:
            item = self.get(base)
            if item:
                return item.get("help", "")
            if " " not in base:
                break
            base = base.rsplit(" ", 1)[0]
        return ""

    def search(self, query: str, limit: int = 400) -> list[dict]:
        q = query.strip().lower()
        if not q:
            return self.commands[:limit]
        words = q.split()
        scored: list[tuple[int, str, dict]] = []
        for item in self.commands:
            cmd = item["cmd"].lower()
            desc = item.get("description", "").lower()
            if not all(w in cmd or w in desc for w in words):
                continue
            if cmd == q:
                score = 0
            elif cmd.startswith(q):
                score = 1
            elif any(cmd.split()[-1].startswith(w) for w in words):
                score = 2
            elif q in cmd:
                score = 3
            else:
                score = 4
            scored.append((score, cmd, item))
        scored.sort(key=lambda x: (x[0], x[1]))
        return [item for _, _, item in scored[:limit]]

    def commands_in(self, category: str) -> list[dict]:
        cat = " ".join(category.split())
        return [c for c in self.commands if c["category"] == cat]

    def categories(self) -> list[dict]:
        """Return a tree of categories with command counts."""
        tree: dict[str, dict] = {}
        for item in self.commands:
            root = item["root"]
            if root in GENERIC_ROOTS:
                root = "general"
            node = tree.setdefault(
                root, {"key": root, "label": ROOT_LABELS.get(root, root), "children": {}, "count": 0}
            )
            node["count"] += 1
            cat = item["category"]
            parts = cat.split()
            cur = node
            for i in range(2, len(parts) + 1):
                subkey = " ".join(parts[:i])
                child = cur["children"].setdefault(
                    subkey,
                    {
                        "key": subkey,
                        "label": category_label(subkey),
                        "children": {},
                        "count": 0,
                    },
                )
                child["count"] += 1
                cur = child

        def flatten(nodes: dict[str, dict]) -> list[dict]:
            result = []
            for key in sorted(nodes, key=lambda k: (k.count(" ") , k)):
                n = nodes[key]
                n["children"] = flatten(n["children"])
                result.append(n)
            return result

        roots = flatten(tree)
        order = {r: i for i, r in enumerate(ROOT_ORDER)}
        roots.sort(key=lambda n: (order.get(n["key"], 99), n["key"]))
        return roots

    def workflows_catalog(self) -> list[dict]:
        return self.commands


@lru_cache(maxsize=1)
def get_catalog() -> CommandCatalog:
    return CommandCatalog()

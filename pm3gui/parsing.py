"""Parsers for Proxmark3 textual output."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

UID_RE = re.compile(r"\bUID\s*[:=]\s*((?:[0-9A-Fa-f]{2}[\s:]*){4,10})", re.I)
UID_ALT_RE = re.compile(r"\b(?:CSN|NUID)\s*[:=]\s*((?:[0-9A-Fa-f]{2}[\s:]*){4,10})", re.I)
ATQA_RE = re.compile(r"\bATQA\s*[:=]\s*((?:[0-9A-Fa-f]{2}\s*){2})", re.I)
SAK_RE = re.compile(r"\bSAK\s*[:=]\s*((?:[0-9A-Fa-f]{2}\s*){1})", re.I)
EM_ID_RE = re.compile(r"(?:EM\s*410x?\s*(?:ID)?|EM TAG ID|TAG ID)\s*[:=]?\s*([0-9A-Fa-f]{10})\b", re.I)
RAW_ID_RE = re.compile(r"\b(?:ID|Raw|Hex)\s*[:=]\s*((?:[0-9A-Fa-f]{2}[\s:]*){4,16})", re.I)

KNOWN_TYPES = [
    ("MIFARE DESFire", "MIFARE DESFire"),
    ("MIFARE Plus", "MIFARE Plus"),
    ("MIFARE Classic", "MIFARE Classic"),
    ("MIFARE Ultralight", "MIFARE Ultralight"),
    ("MIFARE Mini", "MIFARE Mini"),
    ("NTAG", "NTAG"),
    ("ISO 15693", "ISO 15693"),
    ("ISO 14443-B", "ISO 14443-B"),
    ("ISO 14443-A", "ISO 14443-A"),
    ("ICLASS", "iCLASS / Picopass"),
    ("PICOPASS", "iCLASS / Picopass"),
    ("FELICA", "FeliCa"),
    ("LEGIC", "LEGIC"),
    ("TOPAZ", "Topaz"),
    ("EM4100", "EM4100"),
    ("EM 410", "EM4100"),
    ("HID PROX", "HID Prox"),
    ("INDALA", "Indala"),
    ("AWID", "AWID"),
    ("IOPROX", "ioProx"),
    ("T55X", "T55xx"),
    ("T5577", "T55xx"),
    ("HITAG", "Hitag"),
    ("FDX-B", "FDX-B"),
    ("NEXWATCH", "NexWatch"),
    ("PARADOX", "Paradox"),
    ("PRESCO", "Presco"),
    ("VIKING", "Viking"),
]

NO_TAG_MARKERS = (
    "no tag found",
    "no known tag found",
    "no known/supported",
    "no known",
    "no supported",
    "tag not found",
    "couldn't find",
    "could not find",
    "couldn't identify",
    "could not identify",
    "no valid tag",
    "no response from card",
    "no tag",
    "failed to read",
)


@dataclass
class CardInfo:
    found: bool = False
    kind: str = ""
    uid: str = ""
    em_id: str = ""
    atqa: str = ""
    sak: str = ""
    protocol: str = ""
    lines: list[str] = field(default_factory=list)
    raw: str = ""

    def chips(self) -> list[tuple[str, str]]:
        items: list[tuple[str, str]] = []
        if self.kind:
            items.append(("Тип", self.kind))
        if self.uid:
            items.append(("UID", self.uid))
        if self.em_id:
            items.append(("ID", self.em_id))
        if self.atqa:
            items.append(("ATQA", self.atqa))
        if self.sak:
            items.append(("SAK", self.sak))
        if self.protocol:
            items.append(("Протокол", self.protocol))
        return items


def _clean_hex(s: str) -> str:
    return re.sub(r"[^0-9A-Fa-f]", "", s).upper()


def parse_scan(text: str) -> CardInfo:
    info = CardInfo(raw=text)
    low = text.lower()
    no_tag = any(m in low for m in NO_TAG_MARKERS)
    m = UID_RE.search(text) or UID_ALT_RE.search(text)
    if m:
        info.uid = _clean_hex(m.group(1))
    m = EM_ID_RE.search(text)
    if m:
        info.em_id = m.group(1).upper()
    if not info.em_id:
        # LF readers often print "ID: 0F0368568B" or "Raw: 2006..."
        for line in text.splitlines():
            if re.search(r"\b(EM|HID|Indala|AWID|ioProx)\b", line, re.I) and ":" in line:
                mm = re.search(r":\s*([0-9A-Fa-f]{8,})", line)
                if mm:
                    info.em_id = mm.group(1).upper()
                    break
    m = ATQA_RE.search(text)
    if m:
        info.atqa = _clean_hex(m.group(1))
    m = SAK_RE.search(text)
    if m:
        info.sak = _clean_hex(m.group(1))
    for token, label in KNOWN_TYPES:
        if token.lower() in low:
            info.kind = label
            break
    # Prefer an explicit Type/Protocol line when present.
    for line in text.splitlines():
        mm = re.match(r"\s*\[?[+\-=#]?\]?\s*(?:Tag\s*type|Type|Protocol|Card type)\s*[:=]\s*(.+)", line, re.I)
        if mm:
            val = mm.group(1).strip()
            if val and len(val) < 60:
                info.kind = val
                break
    if "14443-a" in low or "iso14443a" in low:
        info.protocol = "ISO 14443-A"
    elif "14443-b" in low or "iso14443b" in low:
        info.protocol = "ISO 14443-B"
    elif "15693" in low:
        info.protocol = "ISO 15693"
    elif "felica" in low:
        info.protocol = "FeliCa"
    elif "iclass" in low or "picopass" in low:
        info.protocol = "iCLASS"
    elif "125" in low or "lf " in low or info.em_id:
        info.protocol = "LF 125 kHz"
    info.found = bool(info.uid or info.em_id or info.kind) and not (
        no_tag and not (info.uid or info.em_id)
    )
    if no_tag and not info.found:
        info.kind = ""
    info.lines = [ln for ln in text.splitlines() if ln.strip()]
    return info


@dataclass
class DeviceInfo:
    client: str = ""
    firmware: str = ""
    bootrom: str = ""
    os: str = ""
    compiler: str = ""
    chip: str = ""
    flash: str = ""
    fpga: list[str] = field(default_factory=list)
    raw: str = ""


def parse_hw_version(text: str) -> DeviceInfo:
    info = DeviceInfo(raw=text)
    section = ""
    for line in text.splitlines():
        stripped = line.strip()
        m = re.match(r"\[\s*(Client|Model|ARM|FPGA|Hardware)\s*\]", stripped, re.I)
        if m:
            section = m.group(1).lower()
            continue
        if not stripped:
            continue
        if section == "client" and not info.client and not stripped.startswith("Compiler"):
            info.client = stripped
        elif section == "model":
            mm = re.match(r"Firmware\s*\.*\s*(.+)", stripped)
            if mm:
                info.firmware = mm.group(1).strip()
        elif section == "arm":
            mm = re.match(r"Bootrom\s*\.*\s*(.+)", stripped)
            if mm:
                info.bootrom = mm.group(1).strip()
            mm = re.match(r"OS\s*\.*\s*(.+)", stripped)
            if mm:
                info.os = mm.group(1).strip()
        elif section == "hardware":
            mm = re.match(r"--=\s*uC:\s*(.+)", stripped)
            if mm:
                info.chip = mm.group(1).strip()
            mm = re.search(r"Embedded flash memory\s+(.+?)\s*$", stripped)
            if mm:
                info.flash = mm.group(1).strip()
        elif section == "fpga":
            if "ncd image" in stripped:
                info.fpga.append(stripped)
        mm = re.match(r"Compiler\s*\.*\s*(.+)", stripped)
        if mm and section == "client":
            info.compiler = mm.group(1).strip()
    return info


def parse_hw_status(text: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in text.splitlines():
        s = re.sub(r"^\[[#=+\-!]\]\s*", "", line.strip())
        if ":" in s:
            k, _, v = s.partition(":")
            result[k.strip().rstrip(".")] = v.strip()
    return result


def dump_layout(size: int) -> tuple[str, list[tuple[int, int, str]]]:
    """Return (kind, sectors) where sectors = (first_block, block_count, type)."""
    if size == 320:
        return "MIFARE Mini (320 B)", [(0, 5, "mini")]
    if size == 1024:
        return "MIFARE Classic 1K (1024 B)", [(s * 4, 4, "1k") for s in range(16)]
    if size == 2048:
        return "MIFARE Classic 2K (2048 B)", [(s * 4, 4, "1k") for s in range(32)]
    if size == 4096:
        sectors = [(s * 4, 4, "1k") for s in range(32)]
        sectors += [(128 + s * 16, 16, "4k") for s in range(8)]
        return "MIFARE Classic 4K (4096 B)", sectors
    if size == 64:
        return "Ultralight / NTAG (64 B)", [(0, 16, "ul")]
    if size in (168, 180, 540, 924):
        return f"NTAG ({size} B)", [(0, size // 4, "ul")]
    return f"Дамп {size} B", [(0, max(1, size // 16), "raw")]


def hexdump(data: bytes, base: int = 0, width: int = 16) -> list[str]:
    lines: list[str] = []
    for off in range(0, len(data), width):
        chunk = data[off:off + width]
        hexpart = " ".join(f"{b:02X}" for b in chunk)
        asciipart = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"{base + off:04X}  {hexpart:<{width * 3 - 1}}  {asciipart}")
    return lines


def read_dump(path: str | Path) -> bytes:
    return Path(path).read_bytes()

"""Recognition of tag-reading commands and saving their results as dumps."""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .parsing import CardInfo, parse_scan

# Command "verbs" which read a tag and therefore produce something worth saving.
READ_VERBS = {
    "search",
    "info",
    "reader",
    "read",
    "detect",
    "scan",
    "list",
    "dump",
}

BANDS = (("hf", "HF"), ("lf", "LF"), ("nfc", "NFC"))


def _words(cmd: str) -> list[str]:
    return [w for w in cmd.strip().lower().split() if not w.startswith("-")]


def band_for(cmd: str) -> str:
    low = cmd.strip().lower()
    for prefix, band in BANDS:
        if low.startswith(prefix + " "):
            return band
    return ""


def is_read_command(cmd: str) -> bool:
    """True for commands that talk to a card (search/info/read/detect/dump)."""
    low = " ".join(cmd.strip().lower().split())
    if not low or band_for(low) == "":
        return False
    words = _words(low)
    if not words:
        return False
    # "hf mf dump --1k -f x" -> last word is the path; look at the verb instead
    for verb in ("search", "info", "reader", "read", "detect", "dump"):
        if verb in words[1:]:
            return True
    return False


@dataclass
class ReadResult:
    """A successful (or at least parsed) tag read."""

    cmd: str
    band: str
    info: CardInfo
    raw: str
    when: float
    port: str = ""
    dump_files: list[str] | None = None

    @property
    def ident(self) -> str:
        return self.info.uid or self.info.em_id

    @property
    def title(self) -> str:
        kind = self.info.kind or "Метка"
        ident = self.ident
        return f"{kind} · {ident}" if ident else kind

    def to_dict(self) -> dict[str, Any]:
        info = self.info
        return {
            "tool": "PM3 - studio",
            "created": datetime.fromtimestamp(self.when).isoformat(timespec="seconds"),
            "command": self.cmd,
            "band": self.band,
            "port": self.port,
            "card": {
                "found": info.found,
                "kind": info.kind,
                "uid": info.uid,
                "em_id": info.em_id,
                "atqa": info.atqa,
                "sak": info.sak,
                "protocol": info.protocol,
            },
            "raw": self.raw,
        }


def slug(text: str, limit: int = 28) -> str:
    text = re.sub(r"[^0-9A-Za-zА-Яа-я]+", "-", text).strip("-").lower()
    return text[:limit] or "tag"


def dump_name(result: ReadResult, when: float | None = None) -> str:
    stamp = datetime.fromtimestamp(when or result.when).strftime("%Y%m%d-%H%M%S")
    ident = re.sub(r"[^0-9A-Fa-f]", "", result.ident) or "noid"
    return f"{result.band.lower()}-{slug(result.info.kind)}-{ident}-{stamp}"


def save_read_dump(
    result: ReadResult, dump_dir: str | Path, when: float | None = None
) -> list[Path]:
    """Write a readable report plus a JSON copy of the read into ``dump_dir``."""
    folder = Path(dump_dir)
    folder.mkdir(parents=True, exist_ok=True)
    base = dump_name(result, when)
    candidate = base
    n = 2
    while (folder / (candidate + ".json")).exists() or (folder / (candidate + ".txt")).exists():
        candidate = f"{base}-{n}"
        n += 1
    base = candidate
    json_path = folder / (base + ".json")
    txt_path = folder / (base + ".txt")

    json_path.write_text(
        json.dumps(result.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    info = result.info
    lines = [
        "PM3 - studio — результат чтения метки",
        "=" * 46,
        f"Команда .... {result.cmd}",
        f"Диапазон ... {result.band}",
        f"Порт ....... {result.port or '—'}",
        f"Время ...... {datetime.fromtimestamp(result.when):%d.%m.%Y %H:%M:%S}",
        "",
        "Данные метки",
        "-" * 46,
        f"Тип ........ {info.kind or '—'}",
        f"UID ........ {info.uid or '—'}",
        f"ID ......... {info.em_id or '—'}",
        f"ATQA ....... {info.atqa or '—'}",
        f"SAK ........ {info.sak or '—'}",
        f"Протокол ... {info.protocol or '—'}",
        "",
        "Полный вывод клиента",
        "-" * 46,
        result.raw.rstrip(),
        "",
    ]
    txt_path.write_text("\n".join(lines), encoding="utf-8")
    result.dump_files = [str(json_path), str(txt_path)]
    return [json_path, txt_path]


def make_result(cmd: str, output: str, port: str = "", when: float | None = None) -> ReadResult:
    text = output
    info = parse_scan(text)
    return ReadResult(
        cmd=cmd,
        band=band_for(cmd),
        info=info,
        raw=text,
        when=when or time.time(),
        port=port,
    )

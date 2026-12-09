"""Application paths and persisted settings."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path

APP_DIR_NAME = "PM3Studio"


def app_data_dir() -> Path:
    base = os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA") or str(Path.home())
    p = Path(base) / APP_DIR_NAME
    p.mkdir(parents=True, exist_ok=True)
    return p


def bundled_path(*parts: str) -> Path:
    """Path to a resource, also when frozen by PyInstaller."""
    import sys

    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base).joinpath(*parts)
    here = Path(__file__).resolve().parent
    first = here.joinpath(*parts)
    if first.exists():
        return first
    # resources baked into the bundle live in <project>/assets, not in pm3gui/
    alt = here.parent.joinpath(*parts)
    return alt if alt.exists() else first


DATA_DIR = app_data_dir()
DUMPS_DIR = DATA_DIR / "dumps"
LOGS_DIR = DATA_DIR / "logs"
SESSION_DIR = DATA_DIR / "session"
for _d in (DUMPS_DIR, LOGS_DIR, SESSION_DIR):
    _d.mkdir(parents=True, exist_ok=True)

SETTINGS_FILE = DATA_DIR / "settings.json"


SETTINGS_VERSION = 2


@dataclass
class Settings:
    client_path: str = ""
    proxspace_root: str = ""
    port: str = ""
    workdir: str = str(SESSION_DIR)
    dump_dir: str = str(DUMPS_DIR)
    auto_connect: bool = True
    confirm_dangerous: bool = True
    show_prompts: bool = True
    auto_scan_on_connect: bool = False
    auto_save_dump: bool = True
    log_dock_open: bool = True
    language: str = "en"
    recent_scans: int = 12
    window_geometry: str = "1320x860"
    ui_scale: float = 1.0
    theme: str = "dark"
    last_page: str = "dashboard"
    favorites: list[str] = field(default_factory=list)
    settings_version: int = SETTINGS_VERSION

    @classmethod
    def load(cls) -> "Settings":
        if SETTINGS_FILE.is_file():
            try:
                raw = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            except Exception:
                raw = {}
            known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
            data = cls(**{k: v for k, v in raw.items() if k in known})
            if int(raw.get("settings_version", 1) or 1) < SETTINGS_VERSION:
                # Settings written by 1.0.1 had no version and defaulted to
                # Russian.  Switch existing installations to English once; a
                # user's later choice is preserved because the version is saved.
                data.language = "en"
                data.settings_version = SETTINGS_VERSION
                data.save()
            return data
        return cls()

    def save(self) -> None:
        try:
            SETTINGS_FILE.write_text(
                json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception:
            pass

    def ensure_dirs(self) -> None:
        for p in (self.workdir, self.dump_dir):
            try:
                Path(p).mkdir(parents=True, exist_ok=True)
            except Exception:
                pass

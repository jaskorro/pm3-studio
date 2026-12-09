#!/usr/bin/env python3
"""Build the embedded Proxmark3 command catalogue from the client itself.

Runs ``proxmark3 --fulltext`` and parses the machine readable command dump into
``pm3gui/data/commands.json``.  Re-run this whenever the client is updated.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "pm3gui" / "data" / "commands.json"

CLIENT_CANDIDATES = [
    Path(r"D:\ProxSpace\pm3\client\proxmark3.exe"),
    Path(r"C:\ProxSpace\pm3\client\proxmark3.exe"),
]
MSYS_CANDIDATES = [
    Path(r"D:\ProxSpace\msys2\mingw64\bin"),
    Path(r"C:\ProxSpace\msys2\mingw64\bin"),
]

SEPARATOR = re.compile(r"^-{20,}\s*$")
USAGE_MARKERS = ("usage:", "examples/notes:", "options:")


def find_client() -> Path:
    env = os.environ.get("PM3_CLIENT")
    if env and Path(env).is_file():
        return Path(env)
    for p in CLIENT_CANDIDATES:
        if p.is_file():
            return p
    raise SystemExit("proxmark3.exe not found; set PM3_CLIENT")


def child_env() -> dict[str, str]:
    env = dict(os.environ)
    for p in MSYS_CANDIDATES:
        if p.is_dir():
            env["PATH"] = str(p) + os.pathsep + env.get("PATH", "")
    return env


def run_client(client: Path, *args: str) -> str:
    proc = subprocess.run(
        [str(client), *args],
        capture_output=True,
        env=child_env(),
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    data = proc.stdout or b""
    if not data:
        data = proc.stderr or b""
    return data.decode("utf-8", "replace")


def parse_fulltext(text: str) -> list[dict]:
    # Drop the leading syntax/help preamble.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n(?=-{20,}\s*\n)", text)
    commands: dict[str, dict] = {}
    for block in blocks:
        lines = block.split("\n")
        # locate the "available offline" marker
        off_idx = next(
            (i for i, ln in enumerate(lines) if ln.strip().lower().startswith("available offline:")),
            None,
        )
        if off_idx is None:
            continue
        # command name = nearest non-empty line above the marker (skip separators)
        cmd = ""
        for ln in reversed(lines[:off_idx]):
            s = ln.strip()
            if not s or SEPARATOR.match(s):
                continue
            cmd = s
            break
        if not cmd or " " == cmd:
            continue
        # Normalise accidental trailing column padding.
        cmd = re.sub(r"\s{2,}.*$", "", cmd).strip()
        offline = "yes" in lines[off_idx].lower().split(":", 1)[-1]
        body = "\n".join(lines[off_idx + 1:]).strip("\n")
        # Remove a trailing separator if present.
        body = SEPARATOR.split(body)[0].rstrip()

        # description: text before usage/options/examples.
        desc_lines: list[str] = []
        for ln in body.split("\n"):
            low = ln.strip().lower()
            if low.startswith(USAGE_MARKERS):
                break
            desc_lines.append(ln)
        desc = " ".join(x.strip() for x in desc_lines if x.strip())
        desc = re.sub(r"\s+", " ", desc).strip()
        if not desc:
            desc = "(без описания)"

        # usage block
        usage = ""
        m = re.search(r"(?im)^usage:\s*\n((?:[ \t]+.*(?:\n|$))*)", body)
        if m:
            usage = m.group(1).strip()

        parts = cmd.split()
        commands[cmd] = {
            "cmd": cmd,
            "offline": offline,
            "description": desc,
            "category": " ".join(parts[:-1]),
            "root": parts[0] if parts else "",
            "usage": usage,
            "help": body,
        }
    return sorted(commands.values(), key=lambda c: c["cmd"])


def main() -> None:
    client = find_client()
    print(f"client: {client}")
    fulltext = run_client(client, "--fulltext")
    if "available offline" not in fulltext:
        raise SystemExit("unexpected --fulltext output")
    commands = parse_fulltext(fulltext)
    version = ""
    try:
        vtxt = run_client(client, "-v")
        m = re.search(r"Client:\s*(.+)", vtxt)
        if m:
            version = m.group(1).strip()
    except Exception:
        pass
    catalog = {
        "client_version": version,
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "count": len(commands),
        "commands": commands,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(catalog, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size:,} bytes, {len(commands)} commands)")


if __name__ == "__main__":
    main()

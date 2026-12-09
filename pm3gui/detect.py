"""Detection of the Proxmark3 client, ProxSpace environment and COM ports."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

CREATE_NO_WINDOW = 0x08000000

PM3_VID_PIDS = ("VID_9AC4&PID_4B8F", "VID_2D2D&PID_504D", "VID_9AC4")

ROOT_CANDIDATES = [
    r"D:\ProxSpace",
    r"C:\ProxSpace",
    r"D:\proxspace",
    r"C:\proxspace",
]

CLIENT_RELATIVE = [
    ("pm3", "client", "proxmark3.exe"),
    ("pm3", "client", "build", "proxmark3.exe"),
    ("proxmark3", "client", "proxmark3.exe"),
    ("proxmark3", "client", "build", "proxmark3.exe"),
    ("proxmark3.exe",),
]


def _run_ps(script: str, timeout: int = 12) -> str:
    exe = shutil.which("powershell.exe") or r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
    try:
        proc = subprocess.run(
            [exe, "-NoProfile", "-NonInteractive", "-Command",
             "$OutputEncoding=[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + script],
            capture_output=True,
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )
        data = proc.stdout or b""
        return data.decode("utf-8", "replace")
    except Exception:
        return ""


def infer_root_from_client(client_path: str | Path) -> str:
    p = Path(client_path).resolve()
    for parent in [p.parent, *p.parents]:
        if (parent / "msys2" / "mingw64" / "bin").is_dir():
            return str(parent)
    # ...\pm3\client\proxmark3.exe -> ProxSpace is two levels above pm3
    try:
        if p.parent.name == "client" and p.parent.parent.name == "pm3":
            return str(p.parent.parent.parent)
    except Exception:
        pass
    return ""


def find_proxspace_root(saved: str = "") -> str:
    env = os.environ.get("PM3_PROXSPACE") or os.environ.get("PROXSPACE")
    if env and Path(env).is_dir():
        return str(Path(env))
    if saved and Path(saved).is_dir():
        return saved
    for cand in ROOT_CANDIDATES:
        if (Path(cand) / "msys2").is_dir() or (Path(cand) / "pm3").is_dir():
            return str(Path(cand))
    # a ProxSpace checkout next to the GUI
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "pm3" / "client").is_dir() or (parent / "msys2").is_dir():
            return str(parent)
    home = Path.home()
    for name in ("ProxSpace", "proxspace"):
        cand = home / name
        if cand.is_dir():
            return str(cand)
    return ""


def find_client(saved: str = "", root: str = "") -> str:
    env = os.environ.get("PM3_CLIENT")
    if env and Path(env).is_file():
        return str(Path(env))
    if saved and Path(saved).is_file():
        return str(Path(saved))
    candidates: list[Path] = []
    if root:
        for rel in CLIENT_RELATIVE:
            candidates.append(Path(root).joinpath(*rel))
    for r in ROOT_CANDIDATES:
        for rel in CLIENT_RELATIVE:
            candidates.append(Path(r).joinpath(*rel))
    which = shutil.which("proxmark3")
    if which:
        candidates.append(Path(which))
    for c in candidates:
        if c.is_file():
            return str(c)
    return ""


def msys_bin_dir(root: str) -> str:
    if root:
        for rel in (("msys2", "mingw64", "bin"), ("msys2", "usr", "bin")):
            p = Path(root).joinpath(*rel)
            if p.is_dir():
                return str(p)
    return ""


def build_env(root: str = "") -> dict[str, str]:
    env = dict(os.environ)
    paths: list[str] = []
    if root:
        for rel in (("msys2", "mingw64", "bin"), ("msys2", "usr", "bin")):
            p = Path(root).joinpath(*rel)
            if p.is_dir():
                paths.append(str(p))
    if paths:
        env["PATH"] = os.pathsep.join(paths + [env.get("PATH", "")])
    env.setdefault("MSYSTEM", "MINGW64")
    return env


def _parse_ports_json(raw: str) -> list[dict]:
    ports: list[dict] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or "|" not in line:
            continue
        name, _, device_id = line.rpartition("|")
        m = re.search(r"\b(COM\d+)\b", name + " " + device_id)
        if not m:
            continue
        port = m.group(1)
        is_pm3 = any(vid in device_id.upper() for vid in PM3_VID_PIDS) or "proxmark" in name.lower()
        ports.append(
            {
                "port": port,
                "name": name.strip(),
                "detail": device_id.strip(),
                "is_pm3": is_pm3,
            }
        )
    # de-duplicate, prefer Proxmark entries
    unique: dict[str, dict] = {}
    for p in ports:
        old = unique.get(p["port"])
        if old is None or (p["is_pm3"] and not old["is_pm3"]):
            unique[p["port"]] = p
    result = list(unique.values())
    result.sort(key=lambda p: (not p["is_pm3"], int(re.sub(r"\D", "", p["port"]) or 999)))
    return result


_PORTS_CACHE: tuple[float, list[dict]] = (0.0, [])
_PORTS_LOCK = threading.Lock()
_PORTS_TTL = 4.0


def list_serial_ports(force: bool = False) -> list[dict]:
    """Enumerate COM ports, memoised for a few seconds.

    Enumeration spawns PowerShell and takes up to a second, so callers that
    refresh the UI should use :func:`list_serial_ports_async`.
    """
    global _PORTS_CACHE
    now = time.time()
    with _PORTS_LOCK:
        stamp, cached = _PORTS_CACHE
        if not force and now - stamp < _PORTS_TTL:
            return [dict(p) for p in cached]
    ports = _list_serial_ports_uncached()
    with _PORTS_LOCK:
        _PORTS_CACHE = (time.time(), [dict(p) for p in ports])
    return ports


def list_serial_ports_async(callback, force: bool = False) -> None:
    """Run :func:`list_serial_ports` in a worker thread and call back on the result."""

    def work() -> None:
        try:
            ports = list_serial_ports(force=force)
        except Exception:
            ports = []
        try:
            callback(ports)
        except Exception:
            pass

    threading.Thread(target=work, name="pm3-ports", daemon=True).start()


def _list_serial_ports_uncached() -> list[dict]:
    raw = _run_ps(
        "Get-CimInstance Win32_PnPEntity | Where-Object { $_.Name -match '\\(COM[0-9]+\\)' } | "
        "ForEach-Object { \"$($_.Name)|$($_.DeviceID)\" }"
    )
    ports = _parse_ports_json(raw)
    if ports:
        return ports
    # fallback: registry list (no device metadata)
    fallback: list[dict] = []
    try:
        import winreg  # type: ignore

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM") as key:
            i = 0
            while True:
                try:
                    dev, value, _ = winreg.EnumValue(key, i)
                    i += 1
                except OSError:
                    break
                if isinstance(value, str) and re.fullmatch(r"COM\d+", value):
                    fallback.append(
                        {"port": value, "name": dev, "detail": "", "is_pm3": "proxmark" in dev.lower()}
                    )
    except Exception:
        pass
    fallback.sort(key=lambda p: int(re.sub(r"\D", "", p["port"]) or 999))
    return fallback


def client_version(client: str, root: str = "") -> str:
    if not client or not Path(client).is_file():
        return ""
    try:
        proc = subprocess.run(
            [client, "-v"],
            capture_output=True,
            timeout=20,
            env=build_env(root),
            creationflags=CREATE_NO_WINDOW,
        )
        txt = (proc.stdout or proc.stderr or b"").decode("utf-8", "replace")
        m = re.search(r"Client:\s*(.+)", txt)
        return m.group(1).strip() if m else ""
    except Exception:
        return ""


def load_catalog_version() -> str:
    from .config import bundled_path

    try:
        data = json.loads(bundled_path("data", "commands.json").read_text(encoding="utf-8"))
        return str(data.get("client_version", ""))
    except Exception:
        return ""

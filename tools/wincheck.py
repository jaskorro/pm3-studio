"""Launch the built exe, find its main window and save a screenshot of it.

    python tools/wincheck.py [path-to-exe]

Used as the final smoke test for ``dist/PM3Studio.exe``: it proves the frozen
application really starts, shows a window and (with a device attached) connects.
"""
from __future__ import annotations

import ctypes
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.shot import capture  # noqa: E402

user32 = ctypes.windll.user32
EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def window_titles(pid: int) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []

    def cb(hwnd, _lparam):
        proc_id = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
        if proc_id.value == pid:
            length = user32.GetWindowTextLengthW(hwnd)
            if length:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                found.append((int(hwnd), buf.value))
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return found


def main() -> int:
    exe = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "PM3Studio.exe"
    if not exe.is_file():
        print("exe not found:", exe)
        return 2
    out = ROOT / "shots" / "app_live.png"
    out.parent.mkdir(parents=True, exist_ok=True)

    proc = subprocess.Popen([str(exe)], cwd=str(exe.parent), close_fds=True)
    deadline = time.time() + 40
    hwnd = 0
    titles: list[tuple[int, str]] = []
    while time.time() < deadline:
        time.sleep(1.0)
        titles = window_titles(proc.pid)
        for h, title in titles:
            if "PM3 Studio" in title:
                hwnd = h
                break
        if hwnd:
            break
        if proc.poll() is not None:
            print("process exited early, code", proc.returncode)
            return 1
    print("windows:", titles)
    if not hwnd:
        print("FAIL: main window not found")
        proc.kill()
        return 1
    time.sleep(6.0)  # let auto-connect finish
    try:
        capture(hwnd, out)
        print("saved", out)
    finally:
        proc.kill()
        try:
            proc.wait(timeout=10)
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

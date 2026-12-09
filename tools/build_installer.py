"""Build the PM3 - studio installer and put the readmes next to it.

Usage::

    python tools/build_installer.py           # build dist/PM3-Studio-Setup.exe
    python tools/build_installer.py --clean   # remove previous build first

The application itself must be built first (``python tools/build.py``).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BUILD = ROOT / "build_installer"
INSTALLER = ROOT / "installer"
NAME = "PM3-Studio-Setup"
APP_EXE = DIST / "PM3-Studio.exe"
USER_README_EN = INSTALLER / "README-USER.txt"
USER_README_RU = INSTALLER / "README-ПОЛЬЗОВАТЕЛЬ.txt"
AGENT_README = INSTALLER / "README-AI-AGENT.md"


def main() -> int:
    args = sys.argv[1:]
    if "--clean" in args:
        for folder in (BUILD,):
            if folder.is_dir():
                print("removing", folder)
                shutil.rmtree(folder, ignore_errors=True)
        for old in (DIST / f"{NAME}.exe",):
            if old.is_file():
                old.unlink()

    if not APP_EXE.is_file():
        print("application exe is missing — run tools/build.py first")
        return 2
    missing = [
        p.name
        for p in (USER_README_EN, USER_README_RU, AGENT_README)
        if not p.is_file()
    ]
    if missing:
        print("installer readmes are missing:", ", ".join(missing))
        return 2

    icon = ROOT / "assets" / "app.ico"
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--console",
        "--name",
        NAME,
        "--icon",
        str(icon),
        "--distpath",
        str(DIST),
        "--workpath",
        str(BUILD),
        "--specpath",
        str(BUILD),
        str(INSTALLER / "setup_app.py"),
    ]
    print(">", " ".join(cmd))
    code = subprocess.call(cmd, cwd=str(ROOT))
    if code != 0:
        return code

    setup = DIST / f"{NAME}.exe"
    if not setup.is_file():
        print("installer was not produced")
        return 1

    # The installer is thin: it copies the application exe that sits next to
    # it. Keeping the app outside avoids "dropper" heuristic false positives
    # (a self-extracting exe with an embedded exe gets quarantined by Defender).
    if icon.is_file():
        shutil.copy2(icon, DIST / icon.name)
    shutil.copy2(AGENT_README, DIST / AGENT_README.name)
    readmes = []
    for source in (USER_README_EN, USER_README_RU):
        target = DIST / source.name
        shutil.copy2(source, target)
        # Notepad on older Windows wants a BOM for UTF-8 text files.
        text = target.read_text(encoding="utf-8")
        target.write_text(text, encoding="utf-8-sig")
        readmes.append(target)

    print()
    print(f"Setup ....... {setup} ({setup.stat().st_size / 1024 / 1024:.1f} MB)")
    print(f"App ......... {APP_EXE} ({APP_EXE.stat().st_size / 1024 / 1024:.1f} MB)")
    for target in readmes:
        print(f"User readme . {target}")
    print(f"Agent readme  {DIST / AGENT_README.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

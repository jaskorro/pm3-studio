"""Build the PM3 Studio executable with PyInstaller.

Usage::

    python tools/build.py            # one-file GUI executable
    python tools/build.py --clean    # remove build/ and dist/ first

The resulting binary is ``dist/PM3-Studio.exe``.  It is self-contained for the
Python/Tk part; the Proxmark3 client itself is taken from ProxSpace.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"
NAME = "PM3-Studio"


def run(args: list[str]) -> None:
    print(">", " ".join(args))
    raise SystemExit(subprocess.call(args, cwd=str(ROOT)))


def main() -> int:
    args = sys.argv[1:]
    if "--clean" in args:
        for folder in (BUILD, DIST):
            if folder.is_dir():
                print("removing", folder)
                shutil.rmtree(folder, ignore_errors=True)

    icon = ROOT / "assets" / "app.ico"
    if not icon.is_file():
        print("icon missing, generating…")
        raise SystemExit(subprocess.call([sys.executable, str(ROOT / "tools" / "make_icon.py")]))

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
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
        "--add-data",
        f"{ROOT / 'pm3gui' / 'data' / 'commands.json'}{';' if sys.platform == 'win32' else ':'}data",
        "--add-data",
        f"{ROOT / 'pm3gui' / 'data' / 'i18n_en.json'}{';' if sys.platform == 'win32' else ':'}data",
        "--add-data",
        f"{icon}{';' if sys.platform == 'win32' else ':'}assets",
        # trim obvious dead weight from the frozen bundle
        "--exclude-module",
        "pytest",
        "--exclude-module",
        "unittest",
        "--exclude-module",
        "pydoc",
        "--exclude-module",
        "test",
        "--exclude-module",
        "distutils",
        "--exclude-module",
        "numpy",
        "--exclude-module",
        "PIL",
        str(ROOT / "app.py"),
    ]
    print(">", " ".join(cmd))
    code = subprocess.call(cmd, cwd=str(ROOT))
    if code != 0:
        return code
    exe = DIST / (NAME + (".exe" if sys.platform == "win32" else ""))
    if exe.is_file():
        print(f"\nBuilt {exe} ({exe.stat().st_size / 1024 / 1024:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

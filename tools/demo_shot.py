"""Screenshot of the live app with a real tag read (development helper)."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["PM3GUI_NO_AUTOCONNECT"] = "1"

import tkinter as tk  # noqa: E402

from pm3gui.ui.mainwindow import MainWindow  # noqa: E402
from tools.shot import capture  # noqa: E402


def main() -> int:
    root = tk.Tk()
    window = MainWindow(root)
    root.geometry("1400x900+30+30")
    root.deiconify()
    root.lift()
    root.attributes("-topmost", True)

    def pump(seconds: float, until=None) -> bool:
        end = time.time() + seconds
        while time.time() < end:
            root.update()
            time.sleep(0.02)
            if until is not None and until():
                return True
        return until is None

    window.settings.port = "COM6"
    window.connect()
    if not pump(60, lambda: window.session.ready):
        print("connect failed")
        return 1
    window.show_page("scanner")
    page = window.pages["scanner"]
    page.start("lf")
    pump(60, lambda: not page._active)
    pump(2.0)
    root.update_idletasks()
    root.update()
    out = ROOT / "shots" / "app_live.png"
    capture(int(root.wm_frame(), 16), out)
    print("saved", out)
    window._closing = True
    try:
        window.session.shutdown()
    except Exception:
        pass
    root.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

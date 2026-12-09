"""Screenshot of the antenna tuning dialog (development helper)."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["PM3GUI_NO_AUTOCONNECT"] = "1"

import tkinter as tk  # noqa: E402

from pm3gui.ui.antenna import TuneDialog  # noqa: E402
from pm3gui.ui.mainwindow import MainWindow  # noqa: E402
from tools.shot import capture  # noqa: E402


def main() -> int:
    root = tk.Tk()
    window = MainWindow(root)
    root.geometry("1400x900+30+30")
    root.deiconify()
    root.lift()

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
    dialog = TuneDialog(window.content, window, "lf")
    dialog.deiconify()
    dialog.attributes("-topmost", True)
    dialog.update()
    dialog.measure()
    pump(40, lambda: dialog._readings.get("lf") is not None)
    dialog.update_idletasks()
    dialog.update()
    time.sleep(0.4)
    capture(int(dialog.wm_frame(), 16), ROOT / "shots" / "antenna.png")
    dialog.close()
    window._closing = True
    window.session.shutdown()
    root.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

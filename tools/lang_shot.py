"""Screenshot the interface after switching it to English (dev helper)."""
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
    page = sys.argv[1] if len(sys.argv) > 1 else "dashboard"
    root = tk.Tk()
    window = MainWindow(root)
    root.geometry("1400x900+30+30")
    root.deiconify()
    root.lift()
    window.settings.language = "en"
    window.apply_language()
    window.show_page(page)
    for _ in range(40):
        root.update()
        time.sleep(0.02)
    out = ROOT / "shots" / f"en-{page}.png"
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

"""Capture every page to shots/ and verify the rendering is not blank.

Also prints simple pixel statistics (unique colours, accent coverage) so layout
regressions are visible without opening the images.
"""
from __future__ import annotations

import os
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["PM3GUI_NO_AUTOCONNECT"] = "1"

import tkinter as tk  # noqa: E402

from pm3gui.ui import theme  # noqa: E402
from pm3gui.ui.mainwindow import MainWindow  # noqa: E402
from tools.shot import capture  # noqa: E402

OUT = ROOT / "shots"


def read_png(path: Path) -> tuple[int, int, bytes]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    width = height = 0
    idat = b""
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        tag = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if tag == b"IHDR":
            width, height, depth, color = struct.unpack(">IIBB", chunk[:10])
            assert depth == 8 and color == 2
        elif tag == b"IDAT":
            idat += chunk
    raw = zlib.decompress(idat)
    stride = width * 3
    rows = bytearray()
    p = 0
    for _ in range(height):
        assert raw[p] == 0
        rows += raw[p + 1:p + 1 + stride]
        p += 1 + stride
    return width, height, bytes(rows)


def stats(path: Path) -> dict:
    w, h, rgb = read_png(path)
    colors: set[int] = set()
    accent = 0
    bright = 0
    total = w * h
    step = max(1, total // 40000)
    for i in range(0, total, step):
        px = rgb[i * 3:i * 3 + 3]
        key = (px[0] << 16) | (px[1] << 8) | px[2]
        colors.add(key)
        r, g, b = px
        if r > 200 and 80 < g < 190 and b < 110:
            accent += 1
        if r + g + b > 240:
            bright += 1
    return {
        "size": (w, h),
        "colors": len(colors),
        "accent%": 100 * accent / max(1, len(range(0, total, step))),
        "bright%": 100 * bright / max(1, len(range(0, total, step))),
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    root = tk.Tk()
    window = MainWindow(root)
    root.geometry("1400x900+30+30")
    root.deiconify()
    root.lift()
    root.attributes("-topmost", True)
    lines: list[str] = []
    failures: list[str] = []
    for key in list(window.pages):
        window.show_page(key)
        root.update_idletasks()
        root.update()
        path = OUT / f"{key}.png"
        try:
            hwnd = int(root.wm_frame(), 16)
            capture(hwnd, path)
            s = stats(path)
            line = (
                f"{key:10s} {s['size'][0]}x{s['size'][1]}  colors={s['colors']:5d}  "
                f"accent={s['accent%']:5.2f}%  bright={s['bright%']:5.2f}%"
            )
            lines.append(line)
            print(line)
            if s["colors"] < 150:
                failures.append(f"{key}: only {s['colors']} colours")
            if key != "console" and s["accent%"] < 0.05:
                failures.append(f"{key}: accent colour missing")
        except Exception as exc:
            failures.append(f"{key}: capture failed {exc}")
            print(f"{key}: CAPTURE FAILED {exc}")
    window._closing = True
    try:
        window.session.shutdown()
    except Exception:
        pass
    root.destroy()

    (OUT / "render.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print()
    if failures:
        print("FAILURES:")
        for f in failures:
            print(" -", f)
        return 1
    print("RENDER CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Development helper: render one page of the app and save a PNG screenshot.

Usage:
    python tools/shot.py <page> <out.png> [--width 1400] [--height 900]
"""
from __future__ import annotations

import ctypes
import os
import struct
import sys
import zlib
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["PM3GUI_NO_AUTOCONNECT"] = "1"

import tkinter as tk  # noqa: E402

from pm3gui.ui.mainwindow import MainWindow  # noqa: E402

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


def _chunk(tag: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def write_png(path: Path, width: int, height: int, bgra: bytes, stride: int) -> None:
    raw = bytearray()
    # GetDIBits was asked for a top-down bitmap (negative biHeight), so rows
    # are already in screen order.
    for y in range(height):
        raw.append(0)
        row = bgra[y * stride: y * stride + width * 4]
        # BGRA -> RGB
        rgb = bytearray(width * 3)
        rgb[0::3] = row[2::4]
        rgb[1::3] = row[1::4]
        rgb[2::3] = row[0::4]
        raw += rgb
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + _chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def capture(hwnd: int, path: Path) -> None:
    rect = RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    width = rect.right - rect.left
    height = rect.bottom - rect.top
    if width <= 0 or height <= 0:
        raise RuntimeError("window has no size")
    hdc = user32.GetWindowDC(hwnd)
    memdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, width, height)
    gdi32.SelectObject(memdc, bmp)
    ok = user32.PrintWindow(hwnd, memdc, 2)
    info = BITMAPINFO()
    info.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    info.bmiHeader.biWidth = width
    info.bmiHeader.biHeight = -height  # top-down
    info.bmiHeader.biPlanes = 1
    info.bmiHeader.biBitCount = 32
    info.bmiHeader.biCompression = 0
    stride = width * 4
    buf = ctypes.create_string_buffer(stride * height)
    gdi32.GetDIBits(memdc, bmp, 0, height, buf, ctypes.byref(info), 0)
    write_png(path, width, height, buf.raw, stride)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(memdc)
    user32.ReleaseDC(hwnd, hdc)
    print(f"captured {width}x{height} PrintWindow={ok} -> {path}")


def main() -> int:
    page = sys.argv[1] if len(sys.argv) > 1 else "dashboard"
    out = Path(sys.argv[2] if len(sys.argv) > 2 else "shot.png")
    root = tk.Tk()
    window = MainWindow(root)
    window.show_page(page)
    root.geometry("1400x900+40+40")
    root.deiconify()
    root.lift()
    root.attributes("-topmost", True)

    def shot():
        try:
            root.update_idletasks()
            root.update()
            hwnd = int(root.wm_frame(), 16)
            print("hwnd", hwnd, flush=True)
            capture(hwnd, out)
        except Exception as exc:
            import traceback

            traceback.print_exc()
            print("capture failed:", exc, flush=True)
        finally:
            window._closing = True
            try:
                window.session.shutdown()
            except Exception:
                pass
            root.destroy()

    root.after(1400, shot)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

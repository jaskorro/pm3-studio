"""Generate ``assets/app.ico`` (and a preview PNG) without third-party libraries.

The artwork is a dark rounded tile with an orange radio/RF mark, matching the
application accent colour.  Every frame is rendered with supersampling so the
small sizes stay legible.
"""
from __future__ import annotations

import math
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

BG_TOP = (0x16, 0x1D, 0x2C)
BG_BOTTOM = (0x0B, 0x0E, 0x14)
BORDER = (0x35, 0x44, 0x63)
ACCENT = (0xFF, 0x7A, 0x18)
ACCENT_LIGHT = (0xFF, 0x9C, 0x4D)

RF_CENTER = (0.325, 0.5)
DOT_R = 0.078
ARCS = ((0.175, 0.058, ACCENT_LIGHT), (0.285, 0.056, ACCENT), (0.395, 0.052, ACCENT))
ARC_HALF_ANGLE = 54.0


def _rounded_rect(x: float, y: float, radius: float) -> bool:
    """Point-in-rounded-square test for the unit square [0,1]."""
    margin = 0.015
    left, top, right, bottom = margin, margin, 1.0 - margin, 1.0 - margin
    if not (left <= x <= right and top <= y <= bottom):
        return False
    dx = max(left + radius - x, 0.0, x - (right - radius))
    dy = max(top + radius - y, 0.0, y - (bottom - radius))
    return dx * dx + dy * dy <= radius * radius


def _sample(x: float, y: float) -> tuple[int, int, int, int]:
    if not _rounded_rect(x, y, 0.215):
        return 0, 0, 0, 0

    # vertical gradient background
    t = min(1.0, max(0.0, (y - 0.015) / 0.97))
    bg = tuple(int(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * t) for i in range(3))

    # rounded border: a thin ring just inside the edge
    if not _rounded_rect(x, y, 0.195):
        return (*BORDER, 255)

    dx = x - RF_CENTER[0]
    dy = y - RF_CENTER[1]
    dist = math.hypot(dx, dy)

    if dist <= DOT_R:
        return (*ACCENT_LIGHT, 255)

    angle = abs(math.degrees(math.atan2(dy, dx)))
    for radius, width, color in ARCS:
        if abs(angle) <= ARC_HALF_ANGLE and abs(dist - radius) <= width / 2:
            return (*color, 255)

    return (*bg, 255)


def render_rgba(size: int) -> bytes:
    ss = 8 if size <= 48 else 4
    big = size * ss
    inv = 1.0 / big
    buf = bytearray(big * big * 4)
    pos = 0
    for py in range(big):
        y = (py + 0.5) * inv
        for px in range(big):
            x = (px + 0.5) * inv
            r, g, b, a = _sample(x, y)
            buf[pos] = r
            buf[pos + 1] = g
            buf[pos + 2] = b
            buf[pos + 3] = a
            pos += 4

    out = bytearray()
    for oy in range(size):
        for ox in range(size):
            tr = tg = tb = ta = 0
            for sy in range(ss):
                row = (oy * ss + sy) * big * 4
                for sx in range(ss):
                    i = row + (ox * ss + sx) * 4
                    tr += buf[i] * buf[i + 3]
                    tg += buf[i + 1] * buf[i + 3]
                    tb += buf[i + 2] * buf[i + 3]
                    ta += buf[i + 3]
            if ta:
                out += bytes((tr // ta, tg // ta, tb // ta, ta // (ss * ss)))
            else:
                out += b"\x00\x00\x00\x00"
    return bytes(out)


def png_bytes(size: int, rgba: bytes) -> bytes:
    raw = bytearray()
    stride = size * 4
    for y in range(size):
        raw.append(0)
        raw += rgba[y * stride:(y + 1) * stride]

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


def bmp_frame(size: int, rgba: bytes) -> bytes:
    """32-bit bottom-up DIB with an AND mask, the classic ICO payload."""
    header = struct.pack(
        "<IiiHHIIiiII",
        40,          # biSize
        size,        # biWidth
        size * 2,    # biHeight (XOR + AND)
        1,           # biPlanes
        32,          # biBitCount
        0,           # biCompression
        size * size * 4,
        0, 0, 0, 0,
    )
    pixels = bytearray()
    for y in range(size - 1, -1, -1):
        row = rgba[y * size * 4:(y + 1) * size * 4]
        for x in range(size):
            r, g, b, a = row[x * 4:x * 4 + 4]
            pixels += bytes((b, g, r, a))
    mask_row = ((size + 31) // 32) * 4
    mask = bytes(mask_row * size)
    return header + bytes(pixels) + mask


def write_ico(path: Path, frames: list[tuple[int, bytes]]) -> None:
    count = len(frames)
    header = struct.pack("<HHH", 0, 1, count)
    offset = 6 + 16 * count
    entries = bytearray()
    payload = bytearray()
    for size, data in frames:
        entries += struct.pack(
            "<BBBBHHII",
            0 if size >= 256 else size,
            0 if size >= 256 else size,
            0,
            0,
            1,
            32,
            len(data),
            offset,
        )
        payload += data
        offset += len(data)
    path.write_bytes(header + bytes(entries) + bytes(payload))


def main() -> int:
    ASSETS.mkdir(parents=True, exist_ok=True)
    sizes = [16, 24, 32, 48, 64, 128, 256]
    frames: list[tuple[int, bytes]] = []
    preview = b""
    for size in sizes:
        rgba = render_rgba(size)
        if size == 256:
            preview = png_bytes(size, rgba)
            data = preview
        else:
            data = bmp_frame(size, rgba)
        frames.append((size, data))
        print(f"  rendered {size}x{size} ({len(data)} B)")
    write_ico(ASSETS / "app.ico", frames)
    (ASSETS / "app.png").write_bytes(preview)
    print("wrote", ASSETS / "app.ico", (ASSETS / "app.ico").stat().st_size, "bytes")
    print("wrote", ASSETS / "app.png", (ASSETS / "app.png").stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

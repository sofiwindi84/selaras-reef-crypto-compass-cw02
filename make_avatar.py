"""Draw the agent avatar with nothing but the standard library.

A deep-teal disc for the reef, a pale compass ring, and a coral needle
pointing north-east: the same picture the bot's name promises. Pixels
are computed directly and packed into a PNG by hand (zlib + crc32),
so the repository needs no imaging dependency to reproduce it.
"""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

SIZE = 512
TEAL = (7, 59, 64)
REEF = (16, 122, 114)
SAND = (238, 220, 178)
CORAL = (240, 113, 84)
FOAM = (214, 240, 234)


def pixel(x: int, y: int) -> tuple[int, int, int]:
    cx = cy = SIZE / 2
    dx, dy = x - cx, y - cy
    dist = math.hypot(dx, dy)
    if dist > 246:
        return TEAL
    if dist > 228:
        return SAND
    # reef shading: gentle diagonal bands under the ring
    band = math.sin((x + 2 * y) / 46.0)
    base = REEF if band > -0.25 else TEAL
    if 150 < dist < 162:
        return FOAM
    # compass needle: a slim diamond along the NE-SW diagonal
    along = (dx - dy) / math.sqrt(2)
    across = (dx + dy) / math.sqrt(2)
    if abs(across) < 26 - abs(along) * 0.16 and abs(along) < 150:
        return CORAL if along > 0 else SAND
    if dist < 30:
        return SAND
    if dist < 16:
        return CORAL
    return base


def chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def main() -> int:
    rows = []
    for y in range(SIZE):
        row = bytearray([0])
        for x in range(SIZE):
            row.extend(pixel(x, y))
        rows.append(bytes(row))
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(b"".join(rows), 9))
    png += chunk(b"IEND", b"")
    out = Path(__file__).resolve().parent / "avatar.png"
    out.write_bytes(png)
    print(f"wrote {out} ({len(png)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

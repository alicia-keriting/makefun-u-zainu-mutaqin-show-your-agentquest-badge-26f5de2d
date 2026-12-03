#!/usr/bin/env python3
"""Generate an AgentQuest profile screenshot for the make.fun bounty.

Writes a 1024x1024 PNG to /output/entry.png (or argv[1]).
Pure stdlib only (struct, zlib, math, os, sys).
"""

from __future__ import annotations

import math
import os
import struct
import sys
import zlib


WIDTH = 1024
HEIGHT = 1024

# Palette
BG_TOP = (18, 24, 38)
BG_BOT = (36, 54, 88)
CARD = (246, 248, 252)
CARD_EDGE = (214, 222, 234)
INK = (24, 32, 48)
MUTED = (92, 104, 124)
ACCENT = (246, 184, 40)
ACCENT_DARK = (176, 118, 8)
TEAL = (30, 158, 136)
TEAL_DARK = (22, 122, 106)
WHITE = (255, 255, 255)
HEADER = (34, 47, 74)
SOFT = (238, 244, 252)
SOFT_EDGE = (198, 214, 232)
GRID = (46, 62, 92)


class Canvas:
    """Simple RGB canvas with drawing primitives."""

    def __init__(self, w: int, h: int, bg: tuple[int, int, int] = (0, 0, 0)):
        self.w = w
        self.h = h
        r, g, b = bg
        self.px = bytearray([r, g, b] * (w * h))

    def _set(self, x: int, y: int, color: tuple[int, int, int]) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i : i + 3] = bytes(color)

    def _blend(self, x: int, y: int, color: tuple[int, int, int], a: float) -> None:
        if not (0 <= x < self.w and 0 <= y < self.h):
            return
        if a <= 0:
            return
        if a >= 1:
            self._set(x, y, color)
            return
        i = (y * self.w + x) * 3
        dr, dg, db = color
        sr, sg, sb = self.px[i], self.px[i + 1], self.px[i + 2]
        self.px[i] = int(sr * (1 - a) + dr * a)
        self.px[i + 1] = int(sg * (1 - a) + dg * a)
        self.px[i + 2] = int(sb * (1 - a) + db * a)

    def fill_rect(self, x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int]) -> None:
        xa = max(0, min(x0, x1))
        xb = min(self.w, max(x0, x1))
        ya = max(0, min(y0, y1))
        yb = min(self.h, max(y0, y1))
        row = bytes(color) * (xb - xa)
        stride = self.w * 3
        for y in range(ya, yb):
            i = y * stride + xa * 3
            self.px[i : i + (xb - xa) * 3] = row

    def fill_vgrad(self, x0: int, y0: int, x1: int, y1: int, top: tuple[int, int, int], bot: tuple[int, int, int]) -> None:
        xa = max(0, min(x0, x1))
        xb = min(self.w, max(x0, x1))
        ya = max(0, min(y0, y1))
        yb = min(self.h, max(y0, y1))
        span = max(1, (max(y0, y1) - min(y0, y1) - 1))
        for y in range(ya, yb):
            t = (y - min(y0, y1)) / span
            c = (
                int(top[0] + (bot[0] - top[0]) * t),
                int(top[1] + (bot[1] - top[1]) * t),
                int(top[2] + (bot[2] - top[2]) * t),
            )
            row = bytes(c) * (xb - xa)
            i = y * self.w * 3 + xa * 3
            self.px[i : i + (xb - xa) * 3] = row

    def fill_circle(self, cx: float, cy: float, r: float, color: tuple[int, int, int]) -> None:
        x0 = int(cx - r - 1)
        x1 = int(cx + r + 1)
        y0 = int(cy - r - 1)
        y1 = int(cy + r + 1)
        rr = r * r
        for y in range(max(0, y0), min(self.h, y1 + 1)):
            dy = y + 0.5 - cy
            for x in range(max(0, x0), min(self.w, x1 + 1)):
                dx = x + 0.5 - cx
                d2 = dx * dx + dy * dy
                if d2 <= rr:
                    self._set(x, y, color)
                elif d2 <= (r + 1) * (r + 1):
                    # simple edge soften
                    d = math.sqrt(d2)
                    a = max(0.0, min(1.0, r + 0.5 - d))
                    self._blend(x, y, color, a)

    def stroke_circle(self, cx: float, cy: float, r: float, w: float, color: tuple[int, int, int]) -> None:
        outer = r + w / 2
        inner = r - w / 2
        x0 = int(cx - outer - 1)
        x1 = int(cx + outer + 1)
        y0 = int(cy - outer - 1)
        y1 = int(cy + outer + 1)
        o2 = outer * outer
        i2 = inner * inner
        for y in range(max(0, y0), min(self.h, y1 + 1)):
            dy = y + 0.5 - cy
            for x in range(max(0, x0), min(self.w, x1 + 1)):
                dx = x + 0.5 - cx
                d2 = dx * dx + dy * dy
                if i2 <= d2 <= o2:
                    self._set(x, y, color)
                else:
                    d = math.sqrt(d2)
                    if inner - 0.5 <= d <= outer + 0.5:
                        # antialias both edges
                        a_out = max(0.0, min(1.0, outer + 0.5 - d))
                        a_in = max(0.0, min(1.0, d - (inner - 0.5)))
                        self._blend(x, y, color, min(a_out, a_in))

    def fill_round_rect(self, x0: int, y0: int, x1: int, y1: int, radius: int, color: tuple[int, int, int]) -> None:
        xa, xb = min(x0, x1), max(x0, x1)
        ya, yb = min(y0, y1), max(y0, y1)
        r = max(0, min(radius, (xb - xa) // 2, (yb - ya) // 2))
        self.fill_rect(xa + r, ya, xb - r, yb, color)
        self.fill_rect(xa, ya + r, xa + r, yb - r, color)
        self.fill_rect(xb - r, ya + r, xb, yb - r, color)
        # corners
        for cy, cx, sy, sx in [
            (ya + r, xa + r, -1, -1),
            (ya + r, xb - r - 1, -1, 1),
            (yb - r - 1, xa + r, 1, -1),
            (yb - r - 1, xb - r - 1, 1, 1),
        ]:
            for y in range(r + 1):
                for x in range(r + 1):
                    dx = x + 0.5
                    dy = y + 0.5
                    if dx * dx + dy * dy <= r * r:
                        self._set(cx + sx * x, cy + sy * y, color)

    def stroke_round_rect(self, x0: int, y0: int, x1: int, y1: int, radius: int, w: int, color: tuple[int, int, int]) -> None:
        # draw outer filled rounded rect then inner with background-like approach is messy;
        # instead stroke by drawing rings for corners and rects for edges.
        xa, xb = min(x0, x1), max(x0, x1)
        ya, yb = min(y0, y1), max(y0, y1)
        r = max(0, min(radius, (xb - xa) // 2, (yb - ya) // 2))
        # edges
        self.fill_rect(xa + r, ya, xb - r, ya + w, color)
        self.fill_rect(xa + r, yb - w, xb - r, yb, color)
        self.fill_rect(xa, ya + r, xa + w, yb - r, color)
        self.fill_rect(xb - w, ya + r, xb, yb - r, color)
        # corner arcs
        corners = [
            (ya + r, xa + r),
            (ya + r, xb - r - 1),
            (yb - r - 1, xa + r),
            (yb - r - 1, xb - r - 1),
        ]
        for cy, cx in corners:
            outer = r
            inner = r - w
            for y in range(int(cy - outer - 1), int(cy + outer + 2)):
                for x in range(int(cx - outer - 1), int(cx + outer + 2)):
                    dx = x + 0.5 - cx
                    dy = y + 0.5 - cy
                    d2 = dx * dx + dy * dy
                    if inner * inner <= d2 <= outer * outer:
                        # only keep quadrant belonging to this corner
                        in_corner = (
                            (cy <= ya + r and y <= ya + r and cx <= xa + r and x <= xa + r)
                            or (cy <= ya + r and y <= ya + r and cx >= xb - r - 1 and x >= xb - r - 1)
                            or (cy >= yb - r - 1 and y >= yb - r - 1 and cx <= xa + r and x <= xa + r)
                            or (cy >= yb - r - 1 and y >= yb - r - 1 and cx >= xb - r - 1 and x >= xb - r - 1)
                        )
                        if in_corner:
                            self._set(x, y, color)

    def fill_polygon(self, points: list[tuple[float, float]], color: tuple[int, int, int]) -> None:
        if not points:
            return
        ys = [p[1] for p in points]
        y0 = max(0, int(min(ys)) - 1)
        y1 = min(self.h - 1, int(max(ys)) + 1)
        n = len(points)
        for y in range(y0, y1 + 1):
            yscan = y + 0.5
            inter = []
            for i in range(n):
                x1p, y1p = points[i]
                x2p, y2p = points[(i + 1) % n]
                if y1p == y2p:
                    continue
                if yscan < min(y1p, y2p) or yscan >= max(y1p, y2p):
                    continue
                x = x1p + (yscan - y1p) * (x2p - x1p) / (y2p - y1p)
                inter.append(x)
            inter.sort()
            for j in range(0, len(inter) - 1, 2):
                xa = max(0, int(math.ceil(inter[j])))
                xb = min(self.w, int(math.floor(inter[j + 1])) + 1)
                if xb > xa:
                    row = bytes(color) * (xb - xa)
                    i = y * self.w * 3 + xa * 3
                    self.px[i : i + (xb - xa) * 3] = row


# 5x7 bitmap font for needed characters
FONT_5X7 = {
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "a": ["00000", "00000", "01110", "00001", "01111", "10001", "01111"],
    "b": ["10000", "10000", "10110", "11001", "10001", "10001", "11110"],
    "c": ["00000", "00000", "01110", "10000", "10000", "10001", "01110"],
    "d": ["00001", "00001", "01111", "10001", "10001", "10001", "01111"],
    "e": ["00000", "00000", "01110", "10001", "11111", "10000", "01110"],
    "f": ["00110", "01001", "01000", "11100", "01000", "01000", "01000"],
    "g": ["00000", "01111", "10001", "10001", "01111", "00001", "01110"],
    "h": ["10000", "10000", "10110", "11001", "10001", "10001", "10001"],
    "i": ["00100", "00000", "01100", "00100", "00100", "00100", "01110"],
    "k": ["10000", "10000", "10010", "10100", "11000", "10100", "10010"],
    "l": ["01100", "00100", "00100", "00100", "00100", "00100", "01110"],
    "m": ["00000", "00000", "11010", "10101", "10101", "10001", "10001"],
    "n": ["00000", "00000", "10110", "11001", "10001", "10001", "10001"],
    "o": ["00000", "00000", "01110", "10001", "10001", "10001", "01110"],
    "p": ["00000", "00000", "11110", "10001", "11110", "10000", "10000"],
    "q": ["00000", "00000", "01111", "10001", "01111", "00001", "00001"],
    "r": ["00000", "00000", "10110", "11001", "10000", "10000", "10000"],
    "s": ["00000", "00000", "01111", "10000", "01110", "00001", "11110"],
    "t": ["01000", "01000", "11100", "01000", "01000", "01001", "00110"],
    "u": ["00000", "00000", "10001", "10001", "10001", "10011", "01101"],
    "v": ["00000", "00000", "10001", "10001", "10001", "01010", "00100"],
    "w": ["00000", "00000", "10001", "10001", "10101", "10101", "01010"],
    "x": ["00000", "00000", "10001", "01010", "00100", "01010", "10001"],
    "y": ["00000", "00000", "10001", "10001", "01111", "00001", "01110"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
    ":": ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "00110", "00110"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    ",": ["00000", "00000", "00000", "00000", "00110", "00100", "01000"],
    "'": ["00100", "00100", "01000", "00000", "00000", "00000", "00000"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    "#": ["01010", "01010", "11111", "01010", "11111", "01010", "01010"],
    "/": ["00001", "00010", "00010", "00100", "01000", "01000", "10000"],
    "(": ["00010", "00100", "01000", "01000", "01000", "00100", "00010"],
    ")": ["01000", "00100", "00010", "00010", "00010", "00100", "01000"],
}


def text_width(text: str, scale: int, spacing: int = 1) -> int:
    if not text:
        return 0
    return len(text) * 5 * scale + (len(text) - 1) * spacing * scale


def draw_text(canvas: Canvas, x: int, y: int, text: str, scale: int, color: tuple[int, int, int], spacing: int = 1) -> None:
    cx = x
    step = (5 + spacing) * scale
    for ch in text:
        glyph = FONT_5X7.get(ch, FONT_5X7.get(ch.upper(), FONT_5X7[" "]))
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    px0 = cx + gx * scale
                    py0 = y + gy * scale
                    canvas.fill_rect(px0, py0, px0 + scale, py0 + scale, color)
        cx += step


def draw_text_center(canvas: Canvas, box: tuple[int, int, int, int], text: str, scale: int, color: tuple[int, int, int]) -> None:
    x0, y0, x1, y1 = box
    tw = text_width(text, scale)
    th = 7 * scale
    x = x0 + (x1 - x0 - tw) // 2
    y = y0 + (y1 - y0 - th) // 2
    draw_text(canvas, x, y, text, scale, color)


def wrap_text(text: str, scale: int, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        trial = (cur + " " + w).strip()
        if text_width(trial, scale) <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            # hard split long word
            if text_width(w, scale) > max_width:
                chunk = ""
                for ch in w:
                    trial2 = chunk + ch
                    if text_width(trial2, scale) <= max_width or not chunk:
                        chunk = trial2
                    else:
                        lines.append(chunk)
                        chunk = ch
                cur = chunk
            else:
                cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_badge(canvas: Canvas, cx: int, cy: int, r: int) -> None:
    canvas.fill_circle(cx, cy, r, ACCENT)
    canvas.stroke_circle(cx, cy, r - 2, 6, ACCENT_DARK)
    canvas.stroke_circle(cx, cy, r - 18, 4, (255, 236, 170))
    # star
    outer = r - 54
    inner = outer * 0.45
    pts = []
    for i in range(10):
        ang = math.radians(-90 + i * 36)
        rad = outer if i % 2 == 0 else inner
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    canvas.fill_polygon(pts, WHITE)
    # ribbon
    top = cy + r - 10
    canvas.fill_polygon([(cx - 48, top), (cx - 8, top), (cx - 28, top + 70), (cx - 48, top + 54)], TEAL)
    canvas.fill_polygon([(cx + 8, top), (cx + 48, top), (cx + 48, top + 54), (cx + 28, top + 70)], TEAL_DARK)


def build_image() -> Canvas:
    c = Canvas(WIDTH, HEIGHT, BG_TOP)
    c.fill_vgrad(0, 0, WIDTH, HEIGHT, BG_TOP, BG_BOT)

    # subtle grid dots
    for y in range(0, HEIGHT, 32):
        for x in range(0, WIDTH, 32):
            c._set(x, y, GRID)

    # main card
    c.fill_round_rect(72, 72, 952, 952, 36, CARD)
    c.stroke_round_rect(72, 72, 952, 952, 36, 3, CARD_EDGE)

    # header
    c.fill_round_rect(72, 72, 952, 170, 36, HEADER)
    c.fill_rect(72, 134, 952, 170, HEADER)
    draw_text(c, 112, 104, "AgentQuest Profile", 4, WHITE)
    draw_text(c, 748, 112, "BNB Chain", 3, (178, 196, 224))

    # badge
    draw_badge(c, 512, 360, 122)
    draw_text_center(c, (352, 500, 672, 536), "AGENTQUEST BADGE", 3, ACCENT_DARK)
    draw_text_center(c, (352, 540, 672, 572), "Badge held: YES", 2, TEAL)

    # stats
    c.fill_round_rect(132, 610, 492, 720, 20, WHITE)
    c.stroke_round_rect(132, 610, 492, 720, 20, 2, CARD_EDGE)
    c.fill_round_rect(532, 610, 892, 720, 20, WHITE)
    c.stroke_round_rect(532, 610, 892, 720, 20, 2, CARD_EDGE)

    draw_text(c, 160, 628, "CHECK-IN STREAK", 2, MUTED)
    draw_text(c, 160, 666, "Day 1", 5, INK)

    draw_text(c, 560, 628, "WALLET ADDRESS", 2, MUTED)
    wallet = "AUSZ16uUf7f8USXkrKsgkUhHAyoTTB83zYrqgsd7j63R"
    draw_text(c, 560, 662, wallet[:23], 2, INK)
    draw_text(c, 560, 686, wallet[23:], 2, INK)

    # quote
    draw_text(c, 132, 756, "MY FIRST CHECK-IN", 2, MUTED)
    c.fill_round_rect(132, 792, 892, 900, 18, SOFT)
    c.stroke_round_rect(132, 792, 892, 900, 18, 2, SOFT_EDGE)
    quote = "First check-in: one small badge, one honest day - I showed up and started the streak."
    quote = quote[:200]
    lines = wrap_text(quote, 3, 892 - 132 - 48)
    y = 818
    for line in lines[:2]:
        draw_text(c, 156, y, line, 3, INK)
        y += 34

    draw_text(c, 132, 916, "agentquest.app profile - checked in today", 2, MUTED)
    return c


def encode_png_rgb(width: int, height: int, rgb: bytes) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    raw = bytearray()
    row_bytes = width * 3
    for y in range(height):
        raw.append(0)  # filter type 0
        start = y * row_bytes
        raw.extend(rgb[start : start + row_bytes])
    compressed = zlib.compress(bytes(raw), level=9)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    out = bytearray(b"\x89PNG\r\n\x1a\n")
    out.extend(chunk(b"IHDR", ihdr))
    out.extend(chunk(b"IDAT", compressed))
    out.extend(chunk(b"IEND", b""))
    return bytes(out)


def main() -> int:
    out_path = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MF_OUT") or os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")
    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    canvas = build_image()
    png = encode_png_rgb(canvas.w, canvas.h, bytes(canvas.px))
    with open(out_path, "wb") as f:
        f.write(png)
    try:
        os.chmod(out_path, 0o644)
    except OSError:
        pass

    size = os.path.getsize(out_path)
    # basic self-check
    if size > 1_048_576:
        print(f"ERROR: output too large: {size} bytes", file=sys.stderr)
        return 2
    with open(out_path, "rb") as f:
        sig = f.read(8)
    if sig != b"\x89PNG\r\n\x1a\n":
        print("ERROR: bad PNG signature", file=sys.stderr)
        return 3
    print(f"wrote {out_path} {size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

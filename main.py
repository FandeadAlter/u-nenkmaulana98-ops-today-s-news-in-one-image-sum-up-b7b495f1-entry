#!/usr/bin/env python3
"""The Sunday Ledger: world news of Sunday 6 December 2026 in one PNG.

Standard library only. A small vector-stroke typeface and flat scene
illustrations are drawn on a supersampled canvas, box-downscaled for
anti-aliasing, and written as a PNG to /output/entry.png (or
$MAKEFUN_OUTPUT_DIR/entry.png outside the grader). No network, no assets:
the day's sourced stories are the data table below.
"""
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersample factor

PAPER = (247, 243, 233)
INK = (24, 24, 28)
MUTED = (92, 88, 80)
RED = (168, 32, 36)
NAVY = (24, 48, 84)
GOLD = (184, 134, 42)
TEAL = (18, 104, 102)
SKY = (174, 205, 226)
SAND = (226, 205, 164)


class Canvas:
    """RGB canvas drawn in output coordinates, stored supersampled."""

    def __init__(self, color):
        self.w, self.h = W * SS, H * SS
        self.px = bytearray(color * (self.w * self.h))

    def _set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(color)

    def rect(self, x, y, w, h, color):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS), int((y + h) * SS)
        row = bytes(color) * max(0, x1 - x0)
        for yy in range(max(0, y0), min(self.h, y1)):
            i = (yy * self.w + max(0, x0)) * 3
            self.px[i:i + len(row)] = row

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def ellipse(self, cx, cy, rx, ry, color):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            dy = (yy / SS - cy) / ry
            if abs(dy) > 1:
                continue
            half = rx * (1 - dy * dy) ** 0.5
            self.rect(cx - half, yy / SS, half * 2, 1 / SS, color)

    def polygon(self, points, color):
        ys = [p[1] for p in points]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = yy / SS
            nodes = []
            for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) / (y2 - y1) * (x2 - x1))
            nodes.sort()
            for a, b in zip(nodes[::2], nodes[1::2]):
                self.rect(a, y, b - a, 1 / SS, color)

    def line(self, x1, y1, x2, y2, width, color):
        """Thick round-capped segment via distance test in its bbox."""
        r = width / 2
        dx, dy = x2 - x1, y2 - y1
        length2 = dx * dx + dy * dy or 1.0
        for yy in range(int((min(y1, y2) - r) * SS), int((max(y1, y2) + r) * SS) + 1):
            y = yy / SS
            for xx in range(int((min(x1, x2) - r) * SS), int((max(x1, x2) + r) * SS) + 1):
                x = xx / SS
                t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length2))
                if (x - (x1 + t * dx)) ** 2 + (y - (y1 + t * dy)) ** 2 <= r * r:
                    self._set(xx, yy, color)

    def polyline(self, points, width, color):
        for a, b in zip(points, points[1:]):
            self.line(a[0], a[1], b[0], b[1], width, color)
        for x, y in points:
            self.circle(x, y, width / 2, color)

    def frame(self, x, y, w, h, width, color):
        self.rect(x, y, w, width, color)
        self.rect(x, y + h - width, w, width, color)
        self.rect(x, y, width, h, color)
        self.rect(x + w - width, y, width, h, color)

    def downscale(self):
        """Box-filter SS x SS blocks into final RGB rows."""
        rows = []
        for y in range(H):
            row = bytearray(W * 3)
            for x in range(W):
                r = g = b = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * self.w + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        r += self.px[i]; g += self.px[i + 1]; b += self.px[i + 2]
                n = SS * SS
                row[x * 3:x * 3 + 3] = bytes((r // n, g // n, b // n))
            rows.append(bytes(row))
        return rows


def write_png(path, rows):
    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    raw = b"".join(b"\x00" + row for row in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)

# --- Vector-stroke typeface -------------------------------------------------
# Glyphs on a grid: baseline y=0, x-height y=7, cap height y=10, descenders
# to y=-3. Each glyph is polylines of "x,y" points separated by ";".
GLYPHS = {
    "A": "0,0 3.5,10 7,0;1.6,3.2 5.4,3.2",
    "B": "0,0 0,10 4,10 6,8.6 6,6.8 4.2,5.4 0,5.4;4.2,5.4 6.4,4 6.4,1.6 4.4,0 0,0",
    "C": "6.8,8.4 4.8,10 2.2,9.4 0.4,6.8 0.4,3.2 2.2,0.6 4.8,0 6.8,1.6",
    "D": "0,0 0,10 3.6,10 6.6,7.4 6.6,2.6 3.6,0 0,0",
    "E": "6.4,10 0,10 0,0 6.6,0;0,5.2 5,5.2",
    "F": "6.4,10 0,10 0,0;0,5.2 5,5.2",
    "G": "6.8,8.4 4.8,10 2.2,9.4 0.4,6.8 0.4,3.2 2.2,0.6 5,0 6.8,1.8 6.8,4 4.4,4",
    "H": "0,0 0,10;7,0 7,10;0,5 7,5",
    "I": "3.5,0 3.5,10;1,10 6,10;1,0 6,0",
    "J": "6.6,10 6.6,2.4 5,0.4 2.4,0.2 0.6,1.8",
    "K": "0,0 0,10;6.6,10 0.6,4.6;2,6 6.8,0",
    "L": "0,10 0,0 6.6,0",
    "M": "0,0 0,10 3.8,4.6 7.6,10 7.6,0",
    "N": "0,0 0,10 7,0 7,10",
    "O": "2.2,0 0.4,2.4 0.4,7.6 2.2,10 4.8,10 6.6,7.6 6.6,2.4 4.8,0 2.2,0",
    "P": "0,0 0,10 4.4,10 6.6,8.4 6.6,6.2 4.4,4.8 0,4.8",
    "Q": "2.2,0 0.4,2.4 0.4,7.6 2.2,10 4.8,10 6.6,7.6 6.6,2.4 4.8,0 2.2,0;4.2,2.2 7.2,-0.6",
    "R": "0,0 0,10 4.4,10 6.6,8.4 6.6,6.2 4.4,4.8 0,4.8;3.8,4.8 6.8,0",
    "S": "6.6,8.6 4.6,10 2,9.6 0.6,7.6 1.6,5.6 5.2,4.2 6.6,2.6 5.4,0.4 2.2,0 0.4,1.6",
    "T": "3.5,0 3.5,10;0,10 7,10",
    "U": "0,10 0,2.6 2,0.2 5,0.2 7,2.6 7,10",
    "V": "0,10 3.5,0 7,10",
    "W": "0,10 1.8,0 3.8,6.4 5.8,0 7.6,10",
    "X": "0,0 7,10;0,10 7,0",
    "Y": "0,10 3.5,5.2 7,10;3.5,5.2 3.5,0",
    "Z": "0,10 7,10 0,0 7,0",
    "a": "6,0 6,7;6,5.4 4.4,7 2,6.8 0.4,4.8 0.4,2 2,0.2 4.4,0.2 6,1.6",
    "b": "0,0 0,10;0,5.6 2,7 4.6,6.8 6.2,4.8 6.2,2 4.6,0.2 2,0 0,1.4",
    "c": "6,5.8 4.4,7 2,6.8 0.4,4.8 0.4,2.2 2,0.2 4.4,0 6,1.4",
    "d": "6.2,0 6.2,10;6.2,5.6 4.4,7 1.8,6.8 0.2,4.8 0.2,2 1.8,0.2 4.4,0 6.2,1.4",
    "e": "0.4,3.8 6,3.8 6,5.2 4.6,7 2,6.8 0.4,4.8 0.4,2.2 2,0.2 4.6,0 6,1.4",
    "f": "5.8,9.8 4.2,10 2.6,8.8 2.6,0;0.6,6.8 4.8,6.8",
    "g": "6,7 6,0.6 4.6,-1.8 2,-2.4 0.4,-1.2;6,5.6 4.4,7 2,6.8 0.4,4.8 0.4,2.2 2,0.2 4.4,0.2 6,1.6",
    "h": "0,0 0,10;0,5.4 2,7 4.6,6.8 6.2,5 6.2,0",
    "i": "2.4,0 2.4,7;2.4,9.6 2.41,9.6",
    "j": "4.4,7 4.4,-0.8 3,-2.4 0.8,-2.2;4.4,9.6 4.41,9.6",
    "k": "0,0 0,10;6,7 0.8,3.2;2.2,4.6 6.2,0",
    "l": "2.4,0 2.4,10",
    "m": "0,0 0,7;0,5.4 1.8,7 3.8,6.8 4.6,5.2 4.6,0;4.6,5.4 6.4,7 8.4,6.8 9.2,5.2 9.2,0",
    "n": "0,0 0,7;0,5.4 2,7 4.6,6.8 6.2,5 6.2,0",
    "o": "2,0 0.4,1.8 0.4,5.2 2,7 4.4,7 6,5.2 6,1.8 4.4,0 2,0",
    "p": "0,-3 0,7;0,5.6 2,7 4.6,6.8 6.2,4.8 6.2,2 4.6,0.2 2,0 0,1.4",
    "q": "6.2,-3 6.2,7;6.2,5.6 4.4,7 1.8,6.8 0.2,4.8 0.2,2 1.8,0.2 4.4,0 6.2,1.4",
    "r": "0,0 0,7;0,5.2 2,7 4.8,6.8",
    "s": "5.8,6 4.2,7 1.8,6.6 0.6,5 1.6,3.6 4.8,2.6 5.8,1.4 4.4,0.2 1.8,0 0.4,1.2",
    "t": "3.2,9.6 3.2,1.4 4.4,0.2 6,0.4;0.8,7 5.8,7",
    "u": "0,7 0,2 1.8,0.2 4.4,0.2 6.2,1.8 6.2,7;6.2,0 6.2,1.8",
    "v": "0,7 3.2,0 6.4,7",
    "w": "0,7 1.6,0 3.4,5 5.2,0 6.8,7",
    "x": "0,0 6.2,7;0,7 6.2,0",
    "y": "0,7 3.2,1.6 6.4,7;3.2,1.6 2.2,-1.6 0.6,-2.6",
    "z": "0.4,7 6,7 0.4,0 6.2,0",
    "0": "2.2,0 0.4,2.4 0.4,7.6 2.2,10 4.8,10 6.6,7.6 6.6,2.4 4.8,0 2.2,0",
    "1": "1.4,8.2 3.8,10 3.8,0;1.2,0 6.2,0",
    "2": "0.6,8.4 2.4,10 5,9.8 6.4,7.8 5.4,5.4 0.4,0 6.8,0",
    "3": "0.8,8.8 3,10 5.4,9.4 6.2,7.4 4.6,5.6 2.6,5.4;4.6,5.6 6.4,3.8 5.6,1.2 3,0 0.6,1.4",
    "4": "4.8,0 4.8,10 0,3.4 7,3.4",
    "5": "6.4,10 1,10 0.8,6 3.4,6.8 6,5.6 6.4,2.6 4.6,0.2 1.4,0.4 0.4,2",
    "6": "6,8.8 4,10 1.8,8.6 0.4,5 0.6,2.2 2.4,0.2 5,0.4 6.4,2.4 5.6,4.8 3.2,5.6 0.8,4.4",
    "7": "0.2,10 6.8,10 3.4,0",
    "8": "2.4,5.2 0.8,6.8 1.6,9.4 3.6,10 5.6,9.4 6.4,6.8 4.8,5.2 2.4,5.2;2.4,5.2 0.6,3.2 1.6,0.8 3.6,0 5.8,0.8 6.6,3.2 4.8,5.2",
    "9": "1,1.2 3,0 5.2,1.4 6.6,5 6.4,7.8 4.6,9.8 2,9.6 0.6,7.6 1.4,5.2 3.8,4.4 6.2,5.6",
    ".": "3,0.2 3.01,0.2",
    ",": "3.4,0.6 2.8,-1.4",
    "'": "3.4,10 2.8,7.6",
    '"': "2,10 1.5,7.6;5,10 4.5,7.6",
    "-": "0.6,3.6 5.8,3.6",
    ":": "3,6.4 3.01,6.4;3,0.4 3.01,0.4",
    ";": "3,6.4 3.01,6.4;3.4,0.6 2.8,-1.4",
    "!": "3.2,10 3.2,3;3.2,0.2 3.21,0.2",
    "?": "0.8,8.6 2.6,10 5.2,9.6 6.2,7.6 3.6,5.2 3.6,3;3.6,0.2 3.61,0.2",
    "(": "5,10.4 3,7.6 3,2.4 5,-0.4",
    ")": "1.4,10.4 3.4,7.6 3.4,2.4 1.4,-0.4",
    "/": "1,-0.4 6,10.4",
    "&": "6.4,0 2,4.6 1,7 2.4,9.6 4.6,9.8 5.4,7.6 0.8,2.8 1.4,0.6 4,0.4 6.8,3",
    "%": "1.8,10 0.4,8.8 1,6.8 3,6.6 3.6,8.6 1.8,10;6.4,10 1,0;5.6,3.4 4.2,2.2 4.8,0.2 6.8,0 7.4,2 5.6,3.4",
    "$": "6.4,8.8 4.6,10 2,9.6 0.8,7.6 2,5.6 5.4,4.2 6.6,2.6 5.2,0.4 2.2,0 0.6,1.8;3.6,-1 3.6,11",
    "+": "3.4,0.6 3.4,6.6;0.4,3.6 6.4,3.6",
    "=": "0.6,5.6 6.2,5.6;0.6,2 6.2,2",
    " ": "",
}
ADVANCE = {" ": 5.4, "i": 5.0, "j": 5.6, "l": 5.0, "f": 6.0, "r": 6.2,
           "t": 6.8, "m": 10.6, "w": 8.2, "M": 9.0, "W": 9.0, "I": 7.0,
           ".": 4.4, ",": 4.4, "'": 4.4, ":": 4.4, ";": 4.4, "!": 4.8,
           "(": 5.4, ")": 5.4, "-": 6.4}


def _glyph_lines(ch):
    spec = GLYPHS.get(ch, GLYPHS["?"])
    if not spec:
        return []
    lines = []
    for part in spec.split(";"):
        pts = []
        for pair in part.split():
            x, y = pair.split(",")
            pts.append((float(x), float(y)))
        lines.append(pts)
    return lines


def text_width(text, size, tracking=0.0):
    scale = size / 10.0
    return sum((ADVANCE.get(ch, 8.6) + tracking) * scale for ch in text)


def draw_text(cv, text, x, y, size, color, weight=0.16, tracking=0.0, align="left"):
    """Draw text with baseline at y; size is cap height in pixels."""
    if align == "center":
        x -= text_width(text, size, tracking) / 2
    elif align == "right":
        x -= text_width(text, size, tracking)
    scale = size / 10.0
    stroke = max(1.1, size * weight)
    cursor = x
    for ch in text:
        for pts in _glyph_lines(ch):
            mapped = [(cursor + px * scale, y - py * scale) for px, py in pts]
            if len(mapped) == 1:
                cv.circle(mapped[0][0], mapped[0][1], stroke * 0.62, color)
            else:
                cv.polyline(mapped, stroke, color)
        cursor += (ADVANCE.get(ch, 8.6) + tracking) * scale
    return cursor


def wrap_text(text, size, max_width, tracking=0.0):
    lines, current = [], ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if text_width(trial, size, tracking) <= max_width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_wrapped(cv, text, x, y, size, max_width, color, line_height,
                 weight=0.15, max_lines=None):
    lines = wrap_text(text, size, max_width)
    if max_lines:
        lines = lines[:max_lines]
    for i, line in enumerate(lines):
        draw_text(cv, line, x, y + i * line_height, size, color, weight)
    return y + len(lines) * line_height

# --- Flat scene illustrations (drawn, never borrowed) -----------------------
def scene_base(cv, x, y, w, h, sky=SKY, ground=SAND):
    cv.rect(x, y, w, h * 0.72, sky)
    cv.rect(x, y + h * 0.72, w, h * 0.28, ground)
    cv.frame(x, y, w, h, 2, INK)


def scene_lead(cv, x, y, w, h):
    """A Texas army-base gate at dawn: pillars, sign, flag, road."""
    scene_base(cv, x, y, w, h, (196, 216, 232), (206, 188, 150))
    cv.circle(x + w * 0.82, y + h * 0.24, h * 0.13, (244, 196, 84))
    cv.polygon([(x, y + h * 0.72), (x + w * 0.3, y + h * 0.52),
                (x + w * 0.55, y + h * 0.72)], (150, 160, 140))
    cv.polygon([(x + w * 0.42, y + h), (x + w * 0.58, y + h),
                (x + w * 0.53, y + h * 0.72), (x + w * 0.47, y + h * 0.72)], (90, 88, 86))
    for px in (0.18, 0.72):  # gate pillars
        cv.rect(x + w * px, y + h * 0.34, w * 0.09, h * 0.5, (168, 150, 128))
        cv.rect(x + w * px - 3, y + h * 0.3, w * 0.09 + 6, h * 0.06, (120, 102, 80))
    cv.rect(x + w * 0.22, y + h * 0.36, w * 0.56, h * 0.15, NAVY)
    draw_text(cv, "FORT HOOD", x + w * 0.5, y + h * 0.475, h * 0.085,
              (255, 255, 255), 0.2, align="center")
    cv.line(x + w * 0.9, y + h * 0.84, x + w * 0.9, y + h * 0.18, 3, INK)
    cv.rect(x + w * 0.9, y + h * 0.18, w * 0.085, h * 0.13, RED)
    cv.rect(x + w * 0.9, y + h * 0.245, w * 0.085, h * 0.065, (255, 255, 255))
    cv.rect(x + w * 0.9, y + h * 0.18, w * 0.04, h * 0.07, NAVY)


def scene_mine(cv, x, y, w, h):
    scene_base(cv, x, y, w, h, (232, 214, 180), (176, 140, 104))
    cv.circle(x + w * 0.8, y + h * 0.22, h * 0.14, (244, 176, 72))
    cv.polygon([(x, y + h * 0.72), (x + w * 0.34, y + h * 0.3),
                (x + w * 0.62, y + h * 0.72)], (138, 112, 92))
    cv.polygon([(x + w * 0.44, y + h * 0.72), (x + w * 0.74, y + h * 0.38),
                (x + w, y + h * 0.72)], (112, 88, 72))
    cv.polyline([(x + w * 0.36, y + h * 0.84), (x + w * 0.5, y + h * 0.4),
                 (x + w * 0.64, y + h * 0.84)], 4, INK)  # headframe
    cv.line(x + w * 0.42, y + h * 0.62, x + w * 0.58, y + h * 0.62, 3, INK)
    cv.circle(x + w * 0.5, y + h * 0.4, 5, GOLD)


def scene_tunnel(cv, x, y, w, h):
    scene_base(cv, x, y, w, h, (70, 76, 96), (60, 58, 62))
    cv.polygon([(x, y + h * 0.72), (x + w * 0.5, y + h * 0.08),
                (x + w, y + h * 0.72)], (86, 104, 92))
    cv.ellipse(x + w * 0.5, y + h * 0.72, w * 0.26, h * 0.42, (28, 26, 30))
    cv.rect(x + w * 0.24, y + h * 0.72, w * 0.52, h * 0.1, (28, 26, 30))
    for fx, fh, col in ((0.44, 0.3, (232, 96, 32)), (0.52, 0.38, (246, 150, 44)),
                        (0.6, 0.26, (232, 96, 32))):
        cv.polygon([(x + w * (fx - 0.05), y + h * 0.8), (x + w * fx, y + h * (0.8 - fh)),
                    (x + w * (fx + 0.05), y + h * 0.8)], col)
    cv.rect(x + w * 0.38, y + h * 0.8, w * 0.26, h * 0.09, (40, 40, 46))


def scene_ukraine(cv, x, y, w, h):
    scene_base(cv, x, y, w, h, (150, 196, 232), (232, 196, 92))
    cv.circle(x + w * 0.18, y + h * 0.2, h * 0.13, (250, 220, 110))
    for i in range(7):  # wheat rows
        cv.line(x + w * (0.08 + i * 0.14), y + h * 0.98,
                x + w * (0.3 + i * 0.08), y + h * 0.74, 2.5, (196, 150, 52))
    cv.rect(x + w * 0.62, y + h * 0.42, w * 0.26, h * 0.3, (210, 204, 196))
    cv.polygon([(x + w * 0.6, y + h * 0.42), (x + w * 0.75, y + h * 0.26),
                (x + w * 0.9, y + h * 0.42)], (120, 84, 72))
    cv.rect(x + w * 0.71, y + h * 0.54, w * 0.08, h * 0.18, (70, 64, 60))


def scene_riyadh(cv, x, y, w, h):
    scene_base(cv, x, y, w, h, (206, 222, 238), (222, 204, 168))
    cv.polygon([(x + w * 0.34, y + h * 0.84), (x + w * 0.5, y + h * 0.1),
                (x + w * 0.66, y + h * 0.84)], (120, 150, 178))  # pyramid tower
    cv.circle(x + w * 0.5, y + h * 0.34, h * 0.07, (250, 226, 150))
    for bx, bh in ((0.08, 0.34), (0.2, 0.46), (0.72, 0.4), (0.84, 0.28)):
        cv.rect(x + w * bx, y + h * (0.84 - bh), w * 0.1, h * bh, (150, 164, 182))
    for i in range(9):  # dotted arc overhead
        t = i / 8
        cv.circle(x + w * (0.06 + 0.6 * t), y + h * (0.3 - 0.24 * (1 - (2 * t - 1) ** 2)),
                  2.6, RED)


def scene_beirut(cv, x, y, w, h):
    scene_base(cv, x, y, w, h, (188, 216, 232), (196, 188, 168))
    for bx, bh in ((0.06, 0.42), (0.2, 0.56), (0.78, 0.5), (0.9, 0.36)):
        cv.rect(x + w * bx, y + h * (0.84 - bh), w * 0.1, h * bh, (214, 206, 192))
    cv.rect(x + w * 0.47, y + h * 0.52, w * 0.05, h * 0.32, (110, 84, 60))  # cedar
    for cy, cw in ((0.3, 0.34), (0.42, 0.44), (0.54, 0.52)):
        cv.ellipse(x + w * 0.5, y + h * cy, w * cw / 2, h * 0.09, (44, 110, 72))


def scene_court(cv, x, y, w, h):
    scene_base(cv, x, y, w, h, (210, 222, 236), (204, 200, 192))
    cv.polygon([(x + w * 0.08, y + h * 0.3), (x + w * 0.5, y + h * 0.1),
                (x + w * 0.92, y + h * 0.3)], (236, 232, 224))
    cv.frame(x + w * 0.08, y + h * 0.1, w * 0.84, h * 0.2, 2, MUTED)
    for i in range(5):
        cv.rect(x + w * (0.16 + i * 0.16), y + h * 0.34, w * 0.06, h * 0.42,
                (240, 236, 228))
    cv.rect(x + w * 0.08, y + h * 0.78, w * 0.84, h * 0.07, (222, 216, 204))
    cv.rect(x + w * 0.04, y + h * 0.87, w * 0.92, h * 0.07, (206, 200, 188))


# --- The day's stories -------------------------------------------------------
# Reported Sunday 6 December 2026; each body names the day events happened.
LEAD = {
    "kicker": "UNITED STATES",
    "headline": "Fort Hood gunman executed by firing squad, first since 1945",
    "body": ("Maj. Nidal Hasan was executed Saturday at Fort Hood, Texas, "
             "where he shot 13 people dead in 2009 - the first U.S. "
             "military execution since 1961."),
    "source": "Associated Press",
    "scene": scene_lead,
    "caption": "The gate at Fort Hood, Texas, drawn for this page.",
}
STORIES = [
    {"kicker": "PAKISTAN", "scene": scene_mine,
     "headline": "Eight hostages killed at mine",
     "body": ("Gunmen seized the Reko Diq mine camp in Balochistan. An "
              "Australian, two South Africans and five Pakistanis died; "
              "all seven attackers were killed."),
     "source": "Associated Press / Reuters"},
    {"kicker": "CHINA", "scene": scene_tunnel,
     "headline": "Tunnel fire in Fujian kills 26",
     "body": ("A truck fire late Friday trapped vehicles in the Jikeng "
              "expressway tunnel at Ningde. State media said 22 died at "
              "the scene and four in hospital."),
     "source": "CCTV / Xinhua, via Reuters"},
    {"kicker": "UKRAINE WAR", "scene": scene_ukraine,
     "headline": "MI6: 600,000 Russian troops killed",
     "body": ("MI6 chief Blaise Metreweli said Saturday over 600,000 "
              "Russian troops have been killed, among 1.6 million "
              "casualties in Ukraine."),
     "source": "Associated Press"},
    {"kicker": "YEMEN / SAUDI ARABIA", "scene": scene_riyadh,
     "headline": "Houthis threaten Riyadh",
     "body": ("The Saudi-led coalition launched a 'decisive response' "
              "Saturday after Houthi attacks; the Houthis threatened "
              "Riyadh's Al Faisaliah Tower."),
     "source": "Reuters"},
    {"kicker": "LEBANON", "scene": scene_beirut,
     "headline": "Hezbollah vows to defend itself",
     "body": ("Leader Naim Qassem said Saturday the group will protest "
              "indefinitely over an explosives case sent to the "
              "Judicial Council."),
     "source": "Reuters"},
    {"kicker": "UNITED STATES", "scene": scene_court,
     "headline": "Mangione: 'not a hero'",
     "body": ("Luigi Mangione apologized in a Saturday court filing for "
              "killing CEO Brian Thompson and asked for 25 years; "
              "prosecutors seek life."),
     "source": "Associated Press"},
]
DATE = "6 December 2026"


# --- Front-page layout -------------------------------------------------------
def source_line(cv, story, x, y):
    draw_text(cv, f"{story['source']} - {DATE}", x, y, 12.5, RED, 0.2)


def card(cv, story, x, y, w, h):
    cv.frame(x, y, w, h, 1.6, (196, 188, 172))
    cv.rect(x, y, w, 5, RED)
    inner = x + 16
    story["scene"](cv, x + w - 112, y + 15, 96, 70)
    draw_text(cv, story["kicker"], inner, y + 32, 12.5, TEAL, 0.22, tracking=0.7)
    end = draw_wrapped(cv, story["headline"], inner, y + 62, 19,
                       w - 142, INK, 24, weight=0.18, max_lines=2)
    end = draw_wrapped(cv, story["body"], inner, y + 104, 13,
                       w - 32, (44, 44, 48), 18, weight=0.13, max_lines=4)
    source_line(cv, story, inner, y + h - 12)


def render():
    cv = Canvas(PAPER)
    margin, width = 36, W - 72
    # Masthead
    draw_text(cv, "THE SUNDAY LEDGER", W / 2, 62, 43, INK, 0.19,
              tracking=1.2, align="center")
    cv.rect(margin, 82, width, 4, INK)
    cv.rect(margin, 90, width, 1.6, INK)
    draw_text(cv, "Sunday, 6 December 2026", margin, 116, 15, INK, 0.18)
    draw_text(cv, "World news in one page", W / 2, 116, 15, MUTED, 0.15,
              align="center")
    draw_text(cv, "Every story sourced and dated", W - margin, 116, 15,
              MUTED, 0.15, align="right")
    cv.rect(margin, 126, width, 1.6, INK)

    # Lead story: text left, scene right.
    lead_y = 140
    draw_text(cv, LEAD["kicker"], margin, lead_y + 18, 14, RED, 0.24, tracking=1.0)
    draw_wrapped(cv, LEAD["headline"], margin, lead_y + 56, 30,
                 566, INK, 35, weight=0.18, max_lines=3)
    draw_wrapped(cv, LEAD["body"], margin, lead_y + 156, 15.5,
                 566, (40, 40, 44), 22, weight=0.13, max_lines=4)
    source_line(cv, LEAD, margin, lead_y + 246)
    scene_x = margin + 596
    LEAD["scene"](cv, scene_x, lead_y + 4, width - 596, 196)
    draw_wrapped(cv, LEAD["caption"], scene_x, lead_y + 220, 12,
                 width - 596, MUTED, 17, weight=0.13, max_lines=2)

    # Six smaller stories in two columns, even weight.
    grid_y = 402
    col_w = (width - 16) / 2
    row_h = (H - 26 - grid_y - 20) / 3
    for i, story in enumerate(STORIES):
        cx = margin + (i % 2) * (col_w + 16)
        cy = grid_y + (i // 2) * (row_h + 10)
        card(cv, story, cx, cy, col_w, row_h)

    draw_text(cv, "Reported as of Sunday morning UTC - events of Saturday are named as such in each story.",
              W / 2, H - 12, 11.5, MUTED, 0.13, align="center")
    return cv


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, render().downscale())
    print(f"wrote {path}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()

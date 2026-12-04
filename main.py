#!/usr/bin/env python3
"""The World Today - Friday 4 December 2026 in one image.

Entry for the make.fun bounty news-image-20261204. A Python 3.13
program, standard library only, no network. It draws a newspaper
front page - masthead, date band, hero story with an AI-illustrated
picture, six more stories with hand-drawn pictograms, a news ticker
and a sources footer - and writes one deterministic 1024x1024 PNG
to /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png).

Everything here is written fresh in the build session: the PNG reader
and writer, the canvas, the 5x7 bitmap font and the pictograms are
all hand-rolled. The hero picture (hero.png, an AI illustration of
a burning tanker in the Strait of Hormuz) is the only external
asset, and it is cover-cropped into its box by this program.
"""

import os
import struct
import zlib

# ---------------------------------------------------------------- PNG read

def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def read_png(path):
    """Decode an 8-bit PNG (grey, RGB, palette or RGBA) to (w, h, rgb)."""
    raw = open(path, "rb").read()
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG: %s" % path)
    pos, idat, plte, trns = 8, bytearray(), None, None
    width = height = bitdepth = ctype = None
    while pos < len(raw):
        (length,) = struct.unpack(">I", raw[pos:pos + 4])
        ctype4 = raw[pos + 4:pos + 8]
        data = raw[pos + 8:pos + 8 + length]
        if ctype4 == b"IHDR":
            width, height, bitdepth, ctype, _, _, _ = struct.unpack(
                ">IIBBBBB", data)
            if bitdepth != 8:
                raise ValueError("only 8-bit PNGs supported")
        elif ctype4 == b"PLTE":
            plte = data
        elif ctype4 == b"tRNS":
            trns = data
        elif ctype4 == b"IDAT":
            idat += data
        elif ctype4 == b"IEND":
            break
        pos += 12 + length
    if ctype == 0:
        channels, bpp = 1, 1
    elif ctype == 2:
        channels, bpp = 3, 3
    elif ctype == 3:
        channels, bpp = 1, 1
    elif ctype == 6:
        channels, bpp = 4, 4
    else:
        raise ValueError("unsupported PNG colour type %d" % ctype)
    stride = width * bpp
    scan = zlib.decompress(bytes(idat))
    if len(scan) != height * (stride + 1):
        raise ValueError("bad PNG scanline length")
    rows = []
    prev = bytearray(stride)
    for y in range(height):
        filt = scan[y * (stride + 1)]
        line = bytearray(scan[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if filt == 0:
            pass
        elif filt == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif filt == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif filt == 3:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif filt == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + _paeth(a, b, c)) & 255
        else:
            raise ValueError("bad PNG filter %d" % filt)
        rows.append(line)
        prev = line
    rgb = bytearray(width * height * 3)
    for y, line in enumerate(rows):
        for x in range(width):
            o = (y * width + x) * 3
            if ctype == 0:
                g = line[x]
                rgb[o] = rgb[o + 1] = rgb[o + 2] = g
            elif ctype == 2:
                rgb[o:o + 3] = line[x * 3:x * 3 + 3]
            elif ctype == 3:
                i = line[x] * 3
                rgb[o:o + 3] = plte[i:i + 3]
            elif ctype == 6:
                a = line[x * 4 + 3]
                if a == 255:
                    rgb[o:o + 3] = line[x * 4:x * 4 + 3]
                elif a == 0:
                    rgb[o] = rgb[o + 1] = rgb[o + 2] = 255
                else:
                    for k in range(3):
                        rgb[o + k] = (line[x * 4 + k] * a +
                                      255 * (255 - a)) // 255
    return width, height, rgb


# --------------------------------------------------------------- PNG write

def _filter_row(kind, line, prev, bpp):
    out = bytearray(len(line))
    if kind == 0:
        out[:] = line
    elif kind == 1:
        out[:bpp] = line[:bpp]
        for i in range(bpp, len(line)):
            out[i] = (line[i] - line[i - bpp]) & 255
    elif kind == 2:
        for i in range(len(line)):
            out[i] = (line[i] - prev[i]) & 255
    elif kind == 3:
        for i in range(len(line)):
            a = line[i - bpp] if i >= bpp else 0
            out[i] = (line[i] - ((a + prev[i]) >> 1)) & 255
    elif kind == 4:
        for i in range(len(line)):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            out[i] = (line[i] - _paeth(a, b, c)) & 255
    return out


def _score(buf):
    return sum(abs(b - 128) for b in buf)


def write_png(path, width, height, rgb):
    """Write RGB bytes as a deterministic PNG (adaptive row filters)."""
    bpp = 3
    stride = width * bpp
    raw = bytearray()
    prev = bytearray(stride)
    for y in range(height):
        line = rgb[y * stride:(y + 1) * stride]
        best, best_score = None, None
        for kind in (0, 1, 2, 3, 4):
            cand = _filter_row(kind, line, prev, bpp)
            s = _score(cand)
            if best_score is None or s < best_score:
                best, best_score, best_kind = cand, s, kind
        raw.append(best_kind)
        raw += best
        prev = bytearray(line)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        return out + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


# ------------------------------------------------------------------ canvas

class Page:
    """An RGB canvas with simple drawing primitives."""

    def __init__(self, width, height, bg):
        self.w, self.h = width, height
        self.px = bytearray(bg * (width * height))

    def put(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            o = (y * self.w + x) * 3
            self.px[o:o + 3] = bytes(color)

    def fill(self, x, y, w, h, color):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(color) * (x1 - x0)
        for yy in range(y0, y1):
            o = (yy * self.w + x0) * 3
            self.px[o:o + (x1 - x0) * 3] = row

    def outline(self, x, y, w, h, color, t=1):
        self.fill(x, y, w, t, color)
        self.fill(x, y + h - t, w, t, color)
        self.fill(x, y, t, h, color)
        self.fill(x + w - t, y, t, h, color)

    def line(self, x0, y0, x1, y1, color, t=1):
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err, x, y = dx - dy, x0, y0
        while True:
            self.fill(x - t // 2, y - t // 2, t, t, color)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x += sx
            if e2 < dx:
                err += dx
                y += sy

    def circle(self, cx, cy, r, color, fill=False):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                d = (xx - cx) ** 2 + (yy - cy) ** 2
                if fill:
                    if d <= r * r:
                        self.put(xx, yy, color)
                else:
                    if (r - 1) ** 2 <= d <= r * r:
                        self.put(xx, yy, color)

    def blit_cover(self, img_w, img_h, img_rgb, x, y, w, h, y_off=0):
        """Cover-crop an image into a box (y_off shifts the crop down)."""
        scale = max(w / img_w, h / img_h)
        sw, sh = int(img_w * scale + 0.5), int(img_h * scale + 0.5)
        sx0 = (sw - w) // 2
        sy0 = min(max(0, (sh - h) // 2 + y_off), sh - h)
        for dy in range(h):
            sy = sy0 + dy
            src_y = min(img_h - 1, int(sy / scale))
            dst_y = y + dy
            if not (0 <= dst_y < self.h):
                continue
            for dx in range(w):
                sx = sx0 + dx
                src_x = min(img_w - 1, int(sx / scale))
                so = (src_y * img_w + src_x) * 3
                do = (dst_y * self.w + x + dx) * 3
                if 0 <= x + dx < self.w:
                    self.px[do:do + 3] = img_rgb[so:so + 3]

# -------------------------------------------------------------------- font
# Hand-drawn 5x7 bitmap font. Each glyph is seven rows of five bits,
# written as one space-separated string; "#" is ink, "." is blank.

_FONT_RAW = {
    "A": "01110 10001 10001 11111 10001 10001 10001",
    "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01110 10001 10000 10000 10000 10001 01110",
    "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01110 10001 10000 10111 10001 10001 01111",
    "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "01110 00100 00100 00100 00100 00100 01110",
    "J": "00111 00010 00010 00010 00010 10010 01100",
    "K": "10001 10010 10100 11000 10100 10010 10001",
    "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001",
    "N": "10001 11001 10101 10011 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110",
    "P": "11110 10001 10001 11110 10000 10000 10000",
    "Q": "01110 10001 10001 10001 10101 10010 01101",
    "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110",
    "V": "10001 10001 10001 10001 10001 01010 00100",
    "W": "10001 10001 10001 10101 10101 11011 10001",
    "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100",
    "Z": "11111 00001 00010 00100 01000 10000 11111",
    "a": "00000 00000 01110 00001 01111 10001 01111",
    "b": "10000 10000 11110 10001 10001 10001 11110",
    "c": "00000 00000 01110 10001 10000 10001 01110",
    "d": "00001 00001 01111 10001 10001 10001 01111",
    "e": "00000 00000 01110 10001 11111 10000 01110",
    "f": "00110 01001 01000 11110 01000 01000 01000",
    "g": "01110 00001 01111 10001 01111 00001 01110",
    "h": "10000 10000 11110 10001 10001 10001 10001",
    "i": "00100 00000 01100 00100 00100 00100 01110",
    "j": "00010 00000 00110 00010 00010 10010 01100",
    "k": "10000 10000 10010 10100 11000 10100 10010",
    "l": "01100 00100 00100 00100 00100 00100 01110",
    "m": "00000 00000 11010 10101 10101 10101 10101",
    "n": "00000 00000 11110 10001 10001 10001 10001",
    "o": "00000 00000 01110 10001 10001 10001 01110",
    "p": "10000 10000 11110 10001 10001 11110 10000",
    "q": "01111 10001 10001 01111 00001 00001 00001",
    "r": "00000 00000 10110 11001 10000 10000 10000",
    "s": "00000 00000 01111 10000 01110 00001 11110",
    "t": "01000 01000 11110 01000 01000 01000 00110",
    "u": "00000 00000 10001 10001 10001 10011 01101",
    "v": "00000 00000 10001 10001 10001 01010 00100",
    "w": "00000 00000 10001 10101 10101 10101 01010",
    "x": "00000 00000 10001 01010 00100 01010 10001",
    "y": "00000 00000 10001 01010 00100 00100 01000",
    "z": "00000 00000 11111 00010 00100 01000 11111",
    "0": "01110 10001 10011 10101 11001 10001 01110",
    "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00010 00100 01000 11111",
    "3": "11110 00001 00001 01110 00001 00001 11110",
    "4": "00010 00110 01010 10010 11111 00010 00010",
    "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "01110 10000 10000 11110 10001 10001 01110",
    "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110",
    "9": "01110 10001 10001 01111 00001 00001 01110",
    " ": "00000 00000 00000 00000 00000 00000 00000",
    ".": "00000 00000 00000 00000 00000 01100 01100",
    ",": "00000 00000 00000 00000 01100 00100 01000",
    ":": "00000 01100 01100 00000 01100 01100 00000",
    ";": "00000 01100 01100 00000 01100 00100 01000",
    "!": "00100 00100 00100 00100 00100 00000 00100",
    "?": "01110 10001 00001 00010 00100 00000 00100",
    "-": "00000 00000 00000 11111 00000 00000 00000",
    "'": "00100 00100 01000 00000 00000 00000 00000",
    '"': "01010 01010 00000 00000 00000 00000 00000",
    "(": "00010 00100 01000 01000 01000 00100 00010",
    ")": "01000 00100 00010 00010 00010 00100 01000",
    "/": "00001 00010 00010 00100 01000 01000 10000",
    "%": "11001 11010 00010 00100 01000 01011 10011",
    "$": "00100 01111 10100 01110 00101 11110 00100",
    "&": "01100 10010 10100 01000 10101 10010 01101",
    "+": "00000 00100 00100 11111 00100 00100 00000",
    "=": "00000 00000 11111 00000 11111 00000 00000",
    "*": "00000 10101 01110 11111 01110 10101 00000",
    "#": "01010 01010 11111 01010 11111 01010 01010",
    "@": "01110 10001 10111 10101 10110 10000 01110",
    "·": "00000 00000 00000 01100 01100 00000 00000",
}

FONT = {}
for _ch, _rows in _FONT_RAW.items():
    _rs = _rows.split(" ")
    assert len(_rs) == 7 and all(len(r) == 5 for r in _rs), _ch
    FONT[_ch] = tuple(tuple(c == "1" for c in r) for r in _rs)
del _FONT_RAW, _ch, _rows, _rs

CHAR_W, CHAR_H = 6, 7  # glyph cell: 5 px + 1 px tracking


def text_width(text, scale):
    return len(text) * CHAR_W * scale - scale if text else 0


def draw_text(page, x, y, text, color, scale=2):
    """Draw text with the bitmap font; returns the width in pixels."""
    cx = x
    for ch in text:
        glyph = FONT.get(ch)
        if glyph is None:
            raise ValueError("no glyph for %r" % ch)
        for row in range(7):
            for col in range(5):
                if glyph[row][col]:
                    page.fill(cx + col * scale, y + row * scale,
                              scale, scale, color)
        cx += CHAR_W * scale
    return cx - x - scale if text else 0


def draw_text_centered(page, cx, y, text, color, scale=2):
    w = text_width(text, scale)
    draw_text(page, cx - w // 2, y, text, color, scale)


def wrap_text(text, max_width, scale):
    """Greedy word wrap; returns a list of lines that fit max_width."""
    per_line = max(1, (max_width + scale) // (CHAR_W * scale))
    words, lines, cur = text.split(" "), [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if len(trial) <= per_line:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            # a single over-long word is hard-split
            while len(word) > per_line:
                lines.append(word[:per_line])
                word = word[per_line:]
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_block(page, x, y, text, color, scale, max_width, leading=None):
    """Draw a wrapped block; returns the y just below the last line."""
    lh = leading if leading is not None else CHAR_H * scale + 3
    for line in wrap_text(text, max_width, scale):
        draw_text(page, x, y, line, color, scale)
        y += lh
    return y

# ------------------------------------------------------------- pictograms
# Each draws inside a square box (x, y, s) with one ink colour.
# All shapes are lines, rectangles and circles from the canvas.

def pic_scales(page, x, y, s, ink):
    u = s / 56.0
    cx = x + int(28 * u)
    page.line(cx, y + int(6 * u), cx, y + int(46 * u), ink, 2)
    page.line(x + int(6 * u), y + int(10 * u), x + int(50 * u),
              y + int(10 * u), ink, 2)
    for px in (x + int(6 * u), x + int(50 * u)):
        page.line(px, y + int(10 * u), px, y + int(22 * u), ink, 1)
        page.line(px - int(8 * u), y + int(22 * u), px + int(8 * u),
                  y + int(22 * u), ink, 2)
        page.line(px - int(8 * u), y + int(22 * u), px, y + int(28 * u),
                  ink, 1)
        page.line(px + int(8 * u), y + int(22 * u), px, y + int(28 * u),
                  ink, 1)
    page.fill(x + int(18 * u), y + int(46 * u), int(20 * u), int(3 * u), ink)
    page.fill(x + int(14 * u), y + int(49 * u), int(28 * u), int(3 * u), ink)


def pic_parliament(page, x, y, s, ink):
    u = s / 56.0
    page.fill(x + int(10 * u), y + int(46 * u), int(36 * u), int(4 * u), ink)
    page.fill(x + int(6 * u), y + int(50 * u), int(44 * u), int(3 * u), ink)
    for i in range(4):
        cx = x + int((12 + i * 11) * u)
        page.fill(cx, y + int(26 * u), int(4 * u), int(20 * u), ink)
    page.fill(x + int(8 * u), y + int(22 * u), int(40 * u), int(4 * u), ink)
    page.line(x + int(16 * u), y + int(22 * u), x + int(28 * u),
              y + int(10 * u), ink, 2)
    page.line(x + int(40 * u), y + int(22 * u), x + int(28 * u),
              y + int(10 * u), ink, 2)
    page.circle(x + int(28 * u), y + int(8 * u), int(3 * u), ink, fill=True)


def pic_flag_dune(page, x, y, s, ink):
    u = s / 56.0
    page.circle(x + int(42 * u), y + int(12 * u), int(6 * u), ink, fill=True)
    page.line(x + int(12 * u), y + int(8 * u), x + int(12 * u),
              y + int(50 * u), ink, 2)
    page.fill(x + int(14 * u), y + int(8 * u), int(20 * u), int(12 * u), ink)
    page.fill(x + int(14 * u), y + int(8 * u), int(6 * u), int(12 * u),
              (247, 243, 232))
    page.line(x + int(2 * u), y + int(44 * u), x + int(20 * u),
              y + int(38 * u), ink, 2)
    page.line(x + int(20 * u), y + int(38 * u), x + int(38 * u),
              y + int(46 * u), ink, 2)
    page.line(x + int(38 * u), y + int(46 * u), x + int(54 * u),
              y + int(40 * u), ink, 2)


def pic_shop(page, x, y, s, ink):
    u = s / 56.0
    page.fill(x + int(6 * u), y + int(12 * u), int(44 * u), int(8 * u), ink)
    for i in range(4):
        page.fill(x + int((8 + i * 11) * u), y + int(12 * u), int(5 * u),
                  int(8 * u), (247, 243, 232))
    page.outline(x + int(8 * u), y + int(20 * u), int(40 * u), int(30 * u),
                 ink, 2)
    page.fill(x + int(22 * u), y + int(30 * u), int(12 * u), int(20 * u), ink)
    page.fill(x + int(11 * u), y + int(24 * u), int(8 * u), int(8 * u), ink)
    page.fill(x + int(37 * u), y + int(24 * u), int(8 * u), int(8 * u), ink)
    page.fill(x + int(40 * u), y + int(36 * u), int(12 * u), int(10 * u), ink)
    draw_text(page, x + int(42 * u), y + int(37 * u), "$", (247, 243, 232), 1)


def pic_quake(page, x, y, s, ink):
    u = s / 56.0
    page.line(x + int(4 * u), y + int(46 * u), x + int(16 * u),
              y + int(38 * u), ink, 2)
    page.line(x + int(16 * u), y + int(38 * u), x + int(26 * u),
              y + int(48 * u), ink, 2)
    page.line(x + int(26 * u), y + int(48 * u), x + int(38 * u),
              y + int(40 * u), ink, 2)
    page.line(x + int(38 * u), y + int(40 * u), x + int(52 * u),
              y + int(48 * u), ink, 2)
    page.fill(x + int(10 * u), y + int(14 * u), int(14 * u), int(12 * u), ink)
    page.line(x + int(8 * u), y + int(14 * u), x + int(17 * u),
              y + int(6 * u), ink, 2)
    page.line(x + int(26 * u), y + int(14 * u), x + int(17 * u),
              y + int(6 * u), ink, 2)
    page.fill(x + int(32 * u), y + int(18 * u), int(12 * u), int(10 * u), ink)
    page.line(x + int(30 * u), y + int(18 * u), x + int(38 * u),
              y + int(11 * u), ink, 2)
    page.line(x + int(46 * u), y + int(18 * u), x + int(38 * u),
              y + int(11 * u), ink, 2)


def pic_money(page, x, y, s, ink):
    u = s / 56.0
    for i, w in enumerate((34, 30, 26)):
        page.fill(x + int((11 + (34 - w) // 2) * u), y + int((34 - i * 8) * u),
                  int(w * u), int(6 * u), ink)
    page.fill(x + int(11 * u), y + int(10 * u), int(34 * u), int(2 * u), ink)
    draw_text(page, x + int(24 * u), y + int(14 * u), "$", ink, 2)
    page.circle(x + int(14 * u), y + int(44 * u), int(6 * u), ink, fill=True)
    page.circle(x + int(42 * u), y + int(44 * u), int(6 * u), ink, fill=True)

# ------------------------------------------------------------------ content
# Friday 4 December 2026, verified against the morning press.
# Deliberately NOT reused from the 3 December entries: the Kyiv
# strikes, Kim in China, the Epstein bill, Buffett, Huang's Senate
# hearing and India's delimitation vote.

PAPER = (247, 243, 232)
INK = (17, 17, 17)
RED = (140, 29, 24)
GREY = (96, 90, 82)
TILE_LINE = (203, 194, 178)
WHITE = (255, 255, 255)

HERO_KICKER = "STRAIT OF HORMUZ"
HERO_HEAD = ["TANKER BLAST", "IN THE GULF"]
HERO_DECK = ("A tanker burns after a mine blast in the Gulf as Trump "
             "hails his blockade - and Tehran vows to break it.")
HERO_STATS = ["9TH MONTH OF THE WAR",
              "2 TANKERS HIT BY MINES",
              "INFLATION IN IRAN: 89%"]
HERO_STAND = ("Escorted lanes stay open, US says. Iran claims tankers "
              "slipped past. Talks stalled.")
HERO_CAPTION = "A tanker burns in the Strait of Hormuz. AI illustration."

TILES = [
    ("RESSA STEPS DOWN", pic_scales,
     "Maria Ressa ends four days on the stand at Duterte's ICC trial; "
     "witness two due Friday."),
    ("WOMEN'S QUOTA PASSES", pic_parliament,
     "Parliament clears three bills paving the way for women's "
     "reservation in India's legislatures."),
    ("UAE QUITS SUDAN QUAD", pic_flag_dune,
     "The UAE quits the Quad group on Sudan, citing differences over "
     "how to reach peace."),
    ("WOOLWORTHS FAKED DEALS", pic_shop,
     "A court rules Woolworths misled shoppers with fake discounts on "
     "Australian shelves."),
    ("QUAKE SHAKES TURKEY", pic_quake,
     "A magnitude 5.5 quake strikes Corum province in central Turkey, "
     "officials say."),
    ("3,302 BILLIONAIRES", pic_money,
     "Billionaire wealth hits a record $19.7 trillion; 3,302 "
     "billionaires, up 13% in a year."),
]

TICKER = [
    "UK MIGRATION 77,000 - LOWEST SINCE 1997 · EL NINO STRONGEST ON RECORD",
    "GAZA FLOODS DISPLACE THOUSANDS · MOON-ROVER WHEEL STOLEN, SOLD ON FACEBOOK",
]

FOOTER = [
    "Sources: Washington Post / Time (Hormuz); Rappler & ICC (Duterte trial); Indian press (Parliament);",
    "AP (Sudan Quad); BBC (Woolworths, quake, migration); UBS (billionaires). Hero picture: AI illustration.",
    "All text and pictograms drawn by this program. make.fun - news-image-20261204",
]


# ------------------------------------------------------------------- layout

def draw_tile(page, tx, ty, tw, th, headline, pic, body):
    page.outline(tx, ty, tw, th, TILE_LINE, 1)
    pic(page, tx + 8, ty + 8, 56, INK)
    hx = tx + 72
    hy = ty + 8
    for line in wrap_text(headline, tw - 80, 3):
        draw_text(page, hx, hy, line, INK, 3)
        hy += 24
    by = ty + 88
    for line in wrap_text(body, tw - 16, 2):
        draw_text(page, tx + 8, by, line, INK, 2)
        by += 17


def build_page():
    page = Page(1024, 1024, PAPER)
    # Masthead
    draw_text_centered(page, 512, 20, "THE WORLD TODAY", INK, 8)
    page.fill(28, 84, 968, 2, INK)
    # Date band
    page.fill(28, 94, 968, 32, RED)
    draw_text_centered(page, 512, 99, "FRIDAY, 4 DECEMBER 2026", WHITE, 3)
    # Hero picture
    here = os.path.dirname(os.path.abspath(__file__))
    iw, ih, irgb = read_png(os.path.join(here, "hero.png"))
    page.outline(28, 140, 600, 300, INK, 2)
    page.blit_cover(iw, ih, irgb, 30, 142, 596, 296, y_off=40)
    draw_text(page, 28, 446, HERO_CAPTION, GREY, 1)
    # Hero text column
    cx = 644
    draw_text(page, cx, 140, HERO_KICKER, RED, 2)
    hy = 162
    for line in HERO_HEAD:
        draw_text(page, cx, hy, line, INK, 4)
        hy += 32
    dy = draw_block(page, cx, 232, HERO_DECK, INK, 2, 352, leading=17)
    sy = dy + 12
    for stat in HERO_STATS:
        page.fill(cx, sy + 2, 8, 8, RED)
        draw_text(page, cx + 16, sy, stat, INK, 2)
        sy += 20
    page.fill(cx, sy + 4, 352, 1, TILE_LINE)
    draw_block(page, cx, sy + 14, HERO_STAND, GREY, 2, 352, leading=17)
    # Tiles: 3 x 2
    tw, th, gap = 304, 168, 16
    for i, (headline, pic, body) in enumerate(TILES):
        tx = 28 + (i % 3) * (tw + gap)
        ty = 480 + (i // 3) * (th + gap)
        draw_tile(page, tx, ty, tw, th, headline, pic, body)
    # Ticker
    page.fill(28, 848, 968, 68, INK)
    draw_text_centered(page, 512, 861, TICKER[0], WHITE, 2)
    draw_text_centered(page, 512, 889, TICKER[1], WHITE, 2)
    # Footer
    page.fill(28, 924, 968, 1, TILE_LINE)
    fy = 934
    for line in FOOTER:
        draw_text(page, 28, fy, line, GREY, 1)
        fy += 12
    return page


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    page = build_page()
    out = os.path.join(out_dir, "entry.png")
    write_png(out, page.w, page.h, page.px)
    print("wrote %s (%d bytes)" % (out, os.path.getsize(out)))


if __name__ == "__main__":
    main()

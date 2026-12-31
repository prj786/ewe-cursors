#!/usr/bin/env python3
"""ewe's cursor themes, drawn from the geometry in this file.

    python3 build.py                  all four themes into dist/
    python3 build.py --only Ewe-White one of them
    python3 build.py --out DIR        somewhere else

Two finishes, each in white and black:

    Ewe-White        Ewe-Black          Delta Sight: flat
    Ewe-Facet-White  Ewe-Facet-Black    Facet Spine: every arrowhead has a fold

A cursor is small enough that scaling one drawing down turns its lines grey, so
every size is drawn for itself: straight bars are whole pixels wide and start on
a pixel, and the outline is never thinner than one. Diagonals and curves are left
to the renderer. Coordinates are the 32-unit canvas the pack was designed on.

Needs rsvg-convert (librsvg) and xcursorgen (xorg-xcursorgen). No hyprcursors on
purpose: when none is named, the hyprcursor library picks the first one it finds,
so installing one could change the pointer of people who never chose it.
"""
from __future__ import annotations

import argparse
import math
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# the sizes [desktop.cursor] size offers, and 30: size 24 on a display at 125 %
SIZES = (24, 30, 36, 48, 60, 72, 96)
FRAMES, FRAME_MS = 24, 30       # a spinner turns once in 0.72 s
ZOOM = 1.4                      # the drawings on their canvas: as tall as other cursors
ZOOM_WIDE = 1.26                # the ones with heads on both sides, which would leave it
SMALL = 30                      # up to here the finest details are simplified

# ewe's neutral ramp and semantic colours (ewe/design/tokens.css)
INKS = {
    "White": dict(fill="#faf9f6", fold="#d5d2cb", line="#0b0a08", ok="#69d6aa", no="#ffa196",
                  link="#76c7ff", on="#0b0a08", ground="a dark scheme"),
    "Black": dict(fill="#0b0a08", fold="#423f3a", line="#faf9f6", ok="#047554", no="#a04038",
                  link="#026a9d", on="#faf9f6", ground="a light scheme"),
}
EWELLOW, INK = "#eeb407", "#0b0a08"
THEMES = {
    "Ewe-White": ("White", False),
    "Ewe-Black": ("Black", False),
    "Ewe-Facet-White": ("White", True),
    "Ewe-Facet-Black": ("Black", True),
}

# ── the pointer: a 47 degree head and a floating tail. The keyway's arch and the
# tail's cap share one centre, (0, 11.70): 2.42 - 0.62 leaves a gap of 1.80 all round
HEAD = ("M 0 0 Q -2.55 5.7 -7.10 11.70 Q -7.50 12.30 -6.75 12.24 L -2.95 12.42 Q -2.42 12.45 -2.42 11.92 "
        "L -2.42 11.70 A 2.42 2.42 0 0 1 2.42 11.70 L 2.42 11.92 Q 2.42 12.45 2.95 12.42 L 6.75 12.24 "
        "Q 7.50 12.30 7.10 11.70 Q 2.55 5.7 0 0 Z")
TAIL = "M -0.62 11.70 A 0.62 0.62 0 0 1 0.62 11.70 L 0.48 16.40 A 0.48 0.48 0 0 1 -0.48 16.40 Z"
LEAN = -34.0

# ── the other heads, all pointing up on the canvas' axis (x = 16)
RESIZE = ("M 16 6.8 Q 14.7 9.5 12 12.1 Q 11.7 12.5 12.2 12.5 L 14.1 12.5 A 1.9 1.9 0 0 1 17.9 12.5 "
          "L 19.8 12.5 Q 20.3 12.5 20 12.1 Q 17.3 9.5 16 6.8 Z")
RESIZE_SMALL = ("M 16 6.8 Q 14.7 9.5 12 12.1 Q 11.7 12.5 12.2 12.5 L 14.9 12.5 A 1.1 1.1 0 0 1 17.1 12.5 "
                "L 19.8 12.5 Q 20.3 12.5 20 12.1 Q 17.3 9.5 16 6.8 Z")
# a right angle at the tip: leaning 45 degrees, both edges run along the pixels
DIAGONAL_SMALL = "M 16 7 L 11.4 11.6 Q 11 12.1 11.6 12.1 L 14.9 12.1 A 1.1 1.1 0 0 1 17.1 12.1 L 20.4 12.1 Q 21 12.1 20.6 11.6 Z"
SPLIT = ("M 16 7.5 Q 14.6 10.1 12 13.2 Q 11.7 13.6 12.2 13.6 L 19.8 13.6 Q 20.3 13.6 20 13.2 "
         "Q 17.4 10.1 16 7.5 Z")
EDGE = ("M 16 8.8 Q 17.5 11.4 20.2 14.2 Q 20.5 14.6 20 14.6 L 17.8 14.6 A 1.85 1.85 0 0 0 14.2 14.6 "
        "L 12 14.6 Q 11.5 14.6 11.8 14.2 Q 14.5 11.4 16 8.8 Z")
SCROLL = ("M 16 7.6 Q 17.7 10.8 20.7 14.5 Q 21 14.9 20.5 14.9 L 17.8 14.9 A 1.85 1.85 0 0 0 14.2 14.9 "
          "L 11.5 14.9 Q 11 14.9 11.3 14.5 Q 14.3 10.8 16 7.6 Z")
MOVE = ("M 16 7 Q 17 9.4 18.45 11.3 Q 18.7 11.6 18.3 11.6 L 17.1 11.6 A 1.15 1.15 0 0 0 14.9 11.6 "
        "L 13.7 11.6 Q 13.3 11.6 13.55 11.3 Q 15 9.4 16 7 Z")
MOVE_SMALL = "M 16 7 Q 17 9.4 18.45 11.3 Q 18.7 11.6 18.3 11.6 L 13.7 11.6 Q 13.3 11.6 13.55 11.3 Q 15 9.4 16 7 Z"

# ── the hands: a folded thumb, short fingers
POINT = ("M 11.3 13.4 L 11.3 9.2 A 1.45 1.45 0 0 1 14.2 9.2 L 14.2 12.4 A 1.25 1.25 0 0 1 16.7 12.6 L 16.7 13.1 "
         "A 1.2 1.2 0 0 1 19.1 13.3 L 19.1 14 A 1.15 1.15 0 0 1 21.4 14.4 L 21.4 17.6 C 21.4 20.5 19.5 22.3 16.4 22.3 "
         "L 13.8 22.3 C 11.2 22.3 9.7 20.8 9.7 18.2 L 9.7 15.2 C 9.7 14.1 10.4 13.4 11.3 13.4 Z")
POINT_CREASE = "M 14.2 12.6 L 14.2 15.2 M 16.7 13.2 L 16.7 15.4 M 19.1 14 L 19.1 15.6"
POINT_THUMB = "M 11.3 14.2 L 11.3 16.5 Q 11.3 17.8 12.8 17.8"
OPEN = ("M 10.6 14.8 L 10.4 11.4 A 1.15 1.15 0 0 1 12.7 11.2 L 13 13.5 L 13.1 10.3 A 1.2 1.2 0 0 1 15.5 10.3 "
        "L 15.5 13.4 L 16 10.7 A 1.2 1.2 0 0 1 18.4 10.9 L 18 13.8 L 18.8 11.9 A 1.1 1.1 0 0 1 21 12.4 L 20.5 17.8 "
        "C 20.3 20.5 18.6 22.1 15.8 22.1 L 13.6 22.1 C 11.5 22.1 10 20.9 9.4 19.2 L 8.7 17.3 A 1.15 1.15 0 0 1 10.6 16.2 Z")
OPEN_CREASE = "M 13 13.5 L 13.2 15.6 M 15.5 13.3 L 15.5 15.6 M 18 13.7 L 17.8 15.7"
FIST = ("M 10.3 14.2 A 1.25 1.25 0 0 1 12.8 13.8 A 1.25 1.25 0 0 1 15.3 13.6 A 1.25 1.25 0 0 1 17.8 13.8 "
        "A 1.2 1.2 0 0 1 20.3 14.4 L 20.3 17.8 C 20.3 20.4 18.6 22 15.8 22 L 13.6 22 C 11.2 22 9.7 20.6 9.7 18.1 "
        "L 9.7 15.3 C 9.7 14.6 10 14.3 10.3 14.2 Z")
FIST_CREASE = "M 12.8 14 L 12.8 16.4 M 15.3 13.8 L 15.3 16.4 M 17.8 14 L 17.8 16.3"


def near(v: float) -> int:
    return math.floor(v + 0.5)


class Pen:
    """One cursor at one size. Parts are added in pixels; every outline goes
    under every fill, so neighbouring parts share one edge instead of cutting
    into each other."""

    def __init__(self, size: int, ink: str, facet: bool, zoom: float = ZOOM):
        self.size, self.ink, self.facet = size, INKS[ink], facet
        self.k = size / 32 * zoom               # pixels per unit
        self.out = max(1.0, 0.72 * self.k)      # the outline, outside the shape
        self.c = size / 2                       # the middle; bars() may move it by half a pixel
        self.half = 0.0
        self.under: list[str] = []
        self.over: list[str] = []

    # ── bars on the pixel grid ──────────────────────────────────────────────
    def bars(self, width: float) -> int:
        """How wide this shape's bars are, in whole pixels. An odd bar has its
        middle in the middle of a pixel, so the whole drawing moves there."""
        w = max(1, near(width * self.k))
        self.half = 0.5 if w % 2 else 0.0
        self.c = self.size / 2 + self.half
        return w

    def end(self, v: float) -> float:
        return near(v * self.k - self.half) + self.half

    def bar(self, x0: float, y0: float, x1: float, y1: float, w: int, deg: float = 0) -> None:
        """A bar along (x0, y0) - (x1, y1), in units from the middle, w pixels thick."""
        if y0 == y1:
            a, b, y = self.end(x0), self.end(x1), near(y0 * self.k)
            box = (a, y - w / 2, b - a, w)
        else:
            a, b, x = self.end(y0), self.end(y1), near(x0 * self.k)
            box = (x - w / 2, a, w, b - a)
        self.rect(*box, r=w / 2 if w > 2 else 0.35 * (w - 1), deg=deg)

    def rect(self, x: float, y: float, w: float, h: float, r: float = 0, deg: float = 0,
             fill: str | None = None) -> None:
        o, t = self.out, 'transform="translate(%.3f %.3f) rotate(%g)"' % (self.c, self.c, deg)
        self.under.append('<rect x="%.3f" y="%.3f" width="%.3f" height="%.3f" rx="%.3f" fill="%s" %s/>'
                          % (x - o, y - o, w + 2 * o, h + 2 * o, r + o * 0.8, self.ink["line"], t))
        self.over.append('<rect x="%.3f" y="%.3f" width="%.3f" height="%.3f" rx="%.3f" fill="%s" %s/>'
                         % (x, y, w, h, r, fill or self.ink["fill"], t))

    # ── free shapes ─────────────────────────────────────────────────────────
    def place(self, deg: float = 0, dx: float = 0, dy: float = 0) -> str:
        return "translate(%.3f %.3f) rotate(%g) scale(%.4f) translate(%.3f %.3f)" % (
            self.c, self.c, deg, self.k, dx - 16, dy - 16)

    def path(self, d: str, t: str, k: float | None = None, sharp: bool = True, fold: float | None = None) -> None:
        """A filled path under the transform t (which scales by k). fold: the x of
        its spine; what lies right of it is the darker face of the Facet finish."""
        k = k or self.k
        join = 'stroke-linejoin="miter" stroke-miterlimit="3.2"' if sharp else 'stroke-linejoin="round"'
        self.under.append('<path transform="%s" d="%s" fill="%s" stroke="%s" stroke-width="%.3f" stroke-linecap="round" %s/>'
                          % (t, d, self.ink["line"], self.ink["line"], 2 * self.out / k, join))
        self.over.append('<path transform="%s" d="%s" fill="%s"/>' % (t, d, self.ink["fill"]))
        if self.facet and fold is not None:
            self.over.append('<g transform="%s"><path d="%s" fill="%s" clip-path="url(#right%d)"/></g>'
                             % (t, d, self.ink["fold"], int(fold)))

    def line(self, d: str, t: str, width: float, color: str | None = None, k: float | None = None) -> None:
        self.over.append('<path transform="%s" d="%s" fill="none" stroke="%s" stroke-width="%.3f" stroke-linecap="round" '
                         'stroke-linejoin="round"/>' % (t, d, color or self.ink["line"], width / (k or self.k)))

    def disc(self, x: float, y: float, r: float, fill: str, stroke: str = "none", w: float = 0, under: bool = False,
             more: str = "") -> None:
        (self.under if under else self.over).append(
            '<circle cx="%.3f" cy="%.3f" r="%.3f" fill="%s" stroke="%s" stroke-width="%.3f" %s/>' % (x, y, r, fill, stroke, w, more))

    def svg(self) -> str:
        u = self.size / 32
        clips = "".join('<clipPath id="right%d"><rect x="%d" y="-40" width="80" height="120"/></clipPath>' % (x, x)
                        for x in (0, 16)) if self.facet else ""
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="{0}" height="{0}" viewBox="0 0 {0} {0}"><defs>'
                '<filter id="s" x="-25%" y="-25%" width="150%" height="150%"><feGaussianBlur in="SourceAlpha" '
                'stdDeviation="{2:.3f}"/></filter>{3}</defs>'
                # the drawing itself never goes through the filter, which would round its colours
                '<g filter="url(#s)" opacity="0.32" transform="translate(0 {1:.3f})">{4}{5}</g>{4}{5}</svg>\n').format(
                    self.size, 0.75 * u, 0.65 * u, clips, "".join(self.under), "".join(self.over))


# ── the shapes. Each returns its hot spot in pixels ──────────────────────────
def arrow(p: Pen, x: float, y: float, deg: float = LEAN, flip: bool = False) -> tuple[float, float]:
    """The pointer with its tip in the middle of the pixel (x, y)."""
    x, y = math.floor(x) + 0.5, math.floor(y) + 0.5
    t = "translate(%.3f %.3f) scale(%.4f %.4f) rotate(%g)" % (x, y, -p.k if flip else p.k, p.k, deg)
    p.path(TAIL, t)
    p.path(HEAD, t, fold=0)
    return x, y


def corner(p: Pen) -> tuple[float, float]:
    """The tip of a pointer in the top left: far enough in for its outline."""
    return arrow(p, p.out * 1.5 + 0.5, p.out * 2.1 + 0.3)


def badge(p: Pen, color: str, glyph: str) -> None:
    """The rounded square at the lower right that says what a drop would do."""
    u = p.size / 32 * 1.2
    w = max(1, near(1.25 * u))                          # the glyph's bars
    b = near((8.6 * u - w) / 2) * 2 + w                 # the square: as odd or even as they are
    p.c = p.size - near(p.out + p.size / 32 * 0.8) - b / 2
    fg = INK if color == EWELLOW else p.ink["line"] if color == p.ink["fill"] else p.ink["on"]
    p.rect(-b / 2, -b / 2, b, b, r=b * 0.28, fill=color)
    n = near((4.6 * u - w) / 2 + 0.2) * 2 + w           # a bar's length
    at, k = "translate(%.3f %.3f) scale(%.4f)" % (p.c, p.c, b / 8.6), b / 8.6
    r = lambda x, y, ww, hh: p.over.append(             # noqa: E731
        '<rect x="%.3f" y="%.3f" width="%.3f" height="%.3f" rx="%.3f" fill="%s"/>'
        % (p.c + x, p.c + y, ww, hh, w * 0.3 if w > 1 else 0, fg))
    if glyph == "+":
        r(-n / 2, -w / 2, n, w)
        r(-w / 2, -n / 2, w, n)
    elif glyph == "=":
        gap = max(w + 1, near(1.9 * u))
        for i, ln in ((-1, n), (0, n - max(1, near(1.1 * u))), (1, n)):
            r(-n / 2, i * gap - w / 2, ln, w)
    elif glyph == ">" and w == 1:
        m = (n - 1) / 2                                 # pixel by pixel: a corner and a diagonal
        r(m - 2.5, -m - 0.5, 3, 1)
        r(m - 0.5, -m - 0.5, 1, 3)
        for i in range(1, n):
            r(m - i - 0.5, -m + i - 0.5, 1, 1)
    elif glyph == ">":
        p.line("M -0.6 -2 L 2 -2 L 2 0.6 M 2 -2 L -2 2", at, 1.25 * k, fg, k)
    elif glyph == "?":
        p.line("M -1.45 -1.5 A 1.45 1.45 0 1 1 0.5 -0.15 Q 0 0.1 0 0.8", at, max(1.1, 1.2 * k), fg, k)
        p.disc(p.c, p.c + 2.35 * k, max(0.6, 0.7 * k), fg)


def forbidden(p: Pen, x: float, y: float, r: float, w: float) -> None:
    p.disc(x, y, r + w / 2 + p.out, p.ink["line"], under=True)
    p.disc(x, y, r, p.ink["line"], p.ink["no"], w)
    a = r * 0.707 - w * 0.2
    p.over.append('<path d="M %.3f %.3f L %.3f %.3f" stroke="%s" stroke-width="%.3f"/>'
                  % (x - a, y - a, x + a, y + a, p.ink["no"], w))


def spinner(p: Pen, x: float, y: float, r: float, turn: float) -> None:
    """A dark dial, a faint track and an arc of ewellow; r is the dial's edge."""
    rim, w = max(0.8, r * 0.1), max(1.4, r * 0.24)
    ring = r - rim - w / 2 - max(0.7, r * 0.14)
    p.disc(x, y, r - rim / 2, p.ink["line"], p.ink["fill"], rim)
    p.disc(x, y, ring, "none", p.ink["fill"], w, more='opacity="0.2"')
    a = math.radians(250)
    p.over.append('<path transform="translate(%.3f %.3f) rotate(%g)" d="M 0 %.3f A %.3f %.3f 0 1 1 %.3f %.3f" fill="none" '
                  'stroke="%s" stroke-width="%.3f" stroke-linecap="round"/>'
                  % (x, y, turn, -ring, ring, ring, ring * math.sin(a), -ring * math.cos(a), EWELLOW, w))


def hand(p: Pen, outline: str, creases: tuple[str, ...], hot: tuple[float, float], edge: float,
         mid: tuple[float, float], at: tuple[float, float] | None = None) -> tuple[float, float]:
    """edge: the x of a finger's straight side, which is put on a pixel's edge.
    mid: the hand's own middle, which goes to at (the canvas' middle)."""
    ax, ay = at or (p.c, p.c)
    x = near(ax + (edge - mid[0]) * p.k) - edge * p.k
    y = near(ay - mid[1] * p.k)
    t = "translate(%.3f %.3f) scale(%.4f)" % (x, y, p.k)
    p.path(outline, t, sharp=False)
    for c in creases:
        p.line(c, t, max(0.9, 0.7 * p.k))
    return x + hot[0] * p.k, y + hot[1] * p.k


def ends(p: Pen, head: str, turns: tuple[float, ...], dy: float = 0) -> None:
    if head is RESIZE and p.size <= SMALL:
        head = RESIZE_SMALL
        if turns[0] % 90:
            head = DIAGONAL_SMALL
            tip = (9 - dy) * p.k * 0.7071               # its corner on a corner of the grid
            dy -= (near(tip - p.half) + p.half - tip) / 0.7071 / p.k
    elif head is MOVE and p.size <= SMALL:
        head = MOVE_SMALL
    for deg in turns:
        p.path(head, p.place(deg, dy=dy), fold=16)


def two_heads(p: Pen, deg: float) -> None:
    if deg % 90:
        w = max(1.5, 1.16 * p.k)
        p.rect(-w / 2, -2.6 * p.k, w, 5.2 * p.k, r=w / 2, deg=deg)
    else:
        p.bar(0, -2.6, 0, 2.6, p.bars(1.16), deg)
    ends(p, RESIZE, (deg, deg + 180))


TURNS = {"n": 0, "ne": 0, "e": 90, "se": 90, "s": 180, "sw": 180, "w": 270, "nw": 270,
         "up": 0, "right": 90, "down": 180, "left": 270, "top": 0, "bottom": 180,
         "ul": 0, "ur": 90, "lr": 180, "ll": 270}


def draw(name: str, size: int, ink: str, facet: bool, turn: float = 0) -> tuple[str, int, int]:
    """(svg, hot x, hot y) of one shape at one size."""
    wide = name in ("ew-resize", "ns-resize", "nwse-resize", "nesw-resize", "col-resize", "row-resize", "move", "all-scroll")
    p = Pen(size, ink, facet, ZOOM_WIDE if wide else ZOOM)
    k, side = p.k, TURNS.get(name.replace("_", "-").split("-")[0], 0)
    hot: tuple[float, float] | None = None

    if name == "default":
        hot = corner(p)
    elif name == "right_ptr":
        hot = arrow(p, size - p.out * 1.5 - 1, p.out * 2.1 + 0.3, flip=True)
    elif name == "center_ptr":
        hot = arrow(p, size / 2, size / 2 - 8.6 * k, 0)
    elif name in ("copy", "alias", "context-menu", "help", "no-drop", "progress"):
        hot = corner(p)
    elif name.startswith("dnd-"):
        p.k *= 0.9
        hot = hand(p, FIST, (FIST_CREASE,), (15, 16), 9.7, (9.7, 12.3), (near(p.out + size / 12), near(p.out + size / 14)))
        p.k = k
    elif name == "pointer":
        hot = hand(p, POINT, (POINT_CREASE, POINT_THUMB), (12.75, 8.2), 11.3, (15.55, 15))
    elif name == "grab":
        hot = hand(p, OPEN, (OPEN_CREASE,), (15.2, 15.5), 15.5, (15, 15.6))
    elif name == "grabbing":
        hot = hand(p, FIST, (FIST_CREASE,), (15.2, 16.5), 9.7, (15, 16.6))
    elif name in ("move", "all-scroll"):
        p.c += 0.5
        ends(p, MOVE, (0, 90, 180, 270))
        if name == "move":
            p.disc(p.c, p.c, 1.55 * k + p.out, p.ink["line"], under=True)
            p.disc(p.c, p.c, 1.55 * k, p.ink["fill"])
        else:
            w = max(1.0, 1.05 * k)
            p.disc(p.c, p.c, 2.2 * k + w / 2 + p.out, p.ink["line"], under=True)
            p.disc(p.c, p.c, 2.2 * k, "none", p.ink["fill"], w)
    elif name in ("text", "vertical-text"):
        w, deg = p.bars(1.36), 90 if name == "vertical-text" else 0
        gap = max(1, near(1.0 * k)) / k
        for s in (-1, 1):
            p.bar(-3.78, s * 6.92, 3.78, s * 6.92, w, deg)
        inner = near(6.92 * k) / k - w / 2 / k - gap
        p.bar(0, -inner, 0, inner, w, deg)
    elif name == "crosshair":
        w = p.bars(1.16)
        for deg in (0, 90, 180, 270):
            p.bar(0, -7.8, 0, -2.7, w, deg)
        p.disc(p.c, p.c, max(1.5, 1.25 * k) + 0.45 * p.out, p.ink["line"], under=True)
        p.disc(p.c, p.c, max(1.5, 1.25 * k), EWELLOW)
    elif name == "cell":
        w = p.bars(4.4)
        a = p.end(6.8)
        p.rect(-a, -w / 2, 2 * a, w)
        p.rect(-w / 2, -a, w, 2 * a)
        p.disc(p.c, p.c, 1.15 * k, p.ink["line"])
    elif name == "dot":
        p.c += 0.5
        w = max(1.0, 1.1 * k)
        p.disc(p.c, p.c, 3.6 * k + w / 2 + p.out, p.ink["line"], under=True)
        p.disc(p.c, p.c, 3.6 * k, "none", p.ink["fill"], w)
        p.disc(p.c, p.c, max(1.2, 1.25 * k), EWELLOW)
    elif name == "dotbox":
        w = p.bars(1.2)
        for deg in (0, 90, 180, 270):
            p.bar(-6.2, -6.2 - w / 2 / k, -6.2, -3.4, w, deg)
            p.bar(-6.2, -6.2, -3.4, -6.2, w, deg)
        p.disc(p.c, p.c, max(1.5, 1.4 * k) + 0.45 * p.out, p.ink["line"], under=True)
        p.disc(p.c, p.c, max(1.5, 1.4 * k), EWELLOW)
    elif name in ("zoom-in", "zoom-out"):
        w = max(1, near(1.25 * k))
        x = near(p.c - 2.2 * k) + (w % 2) / 2
        a, b, hw = x + 5.6 * 0.707 * k + 1.3 * k, x + 9.7 * k, max(1.5, 1.3 * k)
        for lst, c, ww in ((p.under, p.ink["line"], hw + 2 * p.out), (p.over, p.ink["fill"], hw)):
            lst.append('<path d="M %.3f %.3f L %.3f %.3f" stroke="%s" stroke-width="%.3f" stroke-linecap="round"/>'
                       % (a, a, b, b, c, ww))
        p.disc(x, x, 4.9 * k + p.out, p.ink["line"], under=True)
        p.disc(x, x, 4.9 * k, p.ink["fill"])
        n = near((4.8 * k - w) / 2) * 2 + w
        for ww, hh in ((n, w), (w, n)) if name == "zoom-in" else ((n, w),):
            p.over.append('<rect x="%.3f" y="%.3f" width="%.3f" height="%.3f" rx="%.3f" fill="%s"/>'
                          % (x - ww / 2, x - hh / 2, ww, hh, w * 0.3 if w > 1 else 0, p.ink["line"]))
        hot = (x, x)
    elif name in ("pencil", "color-picker"):
        # upright, tip down, leaning 45 degrees: the fold runs along its spine
        t = p.place(45)
        if name == "pencil":
            p.path("M 16 27.9 L 13.6 23.5 L 18.4 23.5 Z", t, fold=16)
            p.path("M 13.6 21.2 L 13.6 7.7 Q 13.6 6.3 15 6.3 L 17 6.3 Q 18.4 6.3 18.4 7.7 L 18.4 21.2 Z", t, fold=16)
        else:
            p.path("M 16 27.9 L 13.9 23.5 L 13.9 13.9 L 18.1 13.9 L 18.1 23.5 Z", t, fold=16)
            p.path("M 13.9 11.6 L 13.9 8 A 2.1 2.1 0 0 1 18.1 8 L 18.1 11.6 Z", t, fold=16)
            p.line("M 16 22.4 L 16 16.6", t, max(1.0, 1.15 * k))
        a = 11.9 * 0.707 * k
        hot = (p.c - a, p.c + a)
    elif name == "x-cursor":
        p.c += 0.5
        for deg in (45, -45):
            w = max(2.0, 2.7 * k)
            p.rect(-w / 2, -7.4 * k, w, 14.8 * k, r=w / 2, deg=deg)
        p.disc(p.c, p.c, max(1.0, 1.15 * k), p.ink["line"])
    elif name in ("ew-resize", "ns-resize", "nwse-resize", "nesw-resize"):
        two_heads(p, {"ew": 90, "ns": 0, "nwse": -45, "nesw": 45}[name.split("-")[0]])
    elif name in ("col-resize", "row-resize"):
        deg = 0 if name == "row-resize" else 90
        p.bar(-7.2, 0, 7.2, 0, p.bars(1.16), deg)
        ends(p, SPLIT, (deg, deg + 180))
    elif name in ("n-resize", "e-resize", "s-resize", "w-resize"):
        w = p.bars(1.2)
        p.bar(0, -0.8, 0, 3.6, w, side)
        p.bar(-6.0, 5.6, 6.0, 5.6, w, side)
        ends(p, EDGE, (side,))
    elif name in ("ne-resize", "se-resize", "sw-resize", "nw-resize"):
        w, s = p.bars(1.2), max(1.5, 1.16 * k)
        p.bar(-5.4, -1.6, -5.4, 5.4 + w / 2 / k, w, side)
        p.bar(-5.4, 5.4, 1.6, 5.4, w, side)
        p.rect(-s / 2, -3.2 * k, s, 5.4 * k, r=s / 2, deg=side + 45)
        ends(p, RESIZE, (side + 45,), dy=-0.4)
    elif name.endswith("-arrow"):
        p.bar(0, -0.7, 0, 8.2, p.bars(1.16), side)
        ends(p, SCROLL, (side,))
        a = 8.4 * k
        hot = {0: (p.c, p.c - a), 90: (p.c + a, p.c), 180: (p.c, p.c + a), 270: (p.c - a, p.c)}[side]
    elif name.endswith("_tee"):
        w = p.bars(1.36)
        p.bar(-7.0, -4.7, 7.0, -4.7, w, side)
        p.bar(0, -2.9, 0, 6.5, w, side)
        a = near(4.7 * k)
        hot = {0: (p.c, p.c - a), 90: (p.c + a, p.c), 180: (p.c, p.c + a), 270: (p.c - a, p.c)}[side]
    elif name.endswith("_angle"):
        w = p.bars(1.36)
        p.bar(-4.9, -4.9 - w / 2 / k, -4.9, 5.9, w, side)
        p.bar(-4.9, -4.9, 5.9, -4.9, w, side)
        a = near(4.9 * k)
        hot = {0: (p.c - a, p.c - a), 90: (p.c + a, p.c - a), 180: (p.c + a, p.c + a), 270: (p.c - a, p.c + a)}[side]
    elif name == "wait":
        p.disc(p.c, p.c, 6.9 * k + 0.6 * p.out, p.ink["line"], under=True)
        spinner(p, p.c, p.c, 6.9 * k, turn)
    elif name == "not-allowed":
        p.c += 0.5
        forbidden(p, p.c, p.c, 5.3 * k, max(1.6, 1.55 * k))
    else:
        raise ValueError("no such shape: " + name)

    # what a drop or a click would do, at the lower right
    base, kind = p.c, name.replace("dnd-", "")
    if hot and kind in ("copy", "alias", "link", "context-menu", "help", "ask"):
        badge(p, *{"copy": (p.ink["ok"], "+"), "alias": (p.ink["link"], ">"), "link": (p.ink["link"], ">"),
                   "context-menu": (p.ink["fill"], "="), "help": (EWELLOW, "?"), "ask": (EWELLOW, "?")}[kind])
    elif hot and kind == "no-drop":
        w = max(1.2, 1.2 * size / 32 * 1.2)
        r = 3.8 * size / 32 * 1.25
        at = size - near(p.out + 0.8 * size / 32) - r - w / 2
        forbidden(p, at, at, r, w)
    elif hot and kind == "progress":
        r = 5.6 * size / 32
        at = size - near(0.9 * size / 32 + 0.4 * p.out) - r
        p.disc(at, at, r + 0.6 * p.out, p.ink["line"], under=True)
        spinner(p, at, at, r, turn)
    p.c = base

    x, y = hot or (p.c, p.c)
    clamp = lambda v: min(size - 1, max(0, math.floor(v)))     # noqa: E731
    return p.svg(), clamp(x), clamp(y)


ANIMATED = ("wait", "progress")
SHAPES = """default right_ptr center_ptr pointer grab grabbing move all-scroll text vertical-text crosshair cell dot
dotbox zoom-in zoom-out pencil color-picker x-cursor ew-resize ns-resize nwse-resize nesw-resize col-resize row-resize
n-resize s-resize e-resize w-resize ne-resize nw-resize se-resize sw-resize up-arrow down-arrow left-arrow right-arrow
top_tee bottom_tee left_tee right_tee ul_angle ur_angle lr_angle ll_angle wait progress not-allowed no-drop copy alias
context-menu help dnd-copy dnd-link dnd-ask dnd-no-drop""".split()

# the other names a shape goes by: X11's font, the freedesktop and Wayland
# (cursor-shape-v1) names, Qt's, and the hashes old toolkits ask for
ALIASES = {
    "default": "arrow left_ptr top_left_arrow",
    "pointer": "hand hand1 hand2 pointing_hand 9d800788f1b08800ae810202380a0822 e29285e634086352946a0e7090d73106",
    "grab": "openhand 5aca4d189052212118709018842178c0",
    "grabbing": "closedhand dnd-move dnd-none 208530c400c041818281048008011002 fcf21c00b30f7e3f83fe0dfd12e71cff",
    "move": "fleur size_all all-resize all_resize 4498f0e0c1937ffe01fd06f973665830 9081237383d90e509aa00f00170e968f",
    "all-scroll": "all_scroll",
    "text": "ibeam xterm",
    "vertical-text": "vertical_text 048008013003cff3c00c801001200000",
    "crosshair": "cross cross_reverse tcross",
    "cell": "plus",
    "dotbox": "dot_box_mask draped_box icon target",
    "zoom-in": "zoom_in f41c0e382c94c0958e07017e42b00462",
    "zoom-out": "zoom_out f41c0e382c97c0938e07017e42800402",
    "pencil": "draft",
    "x-cursor": "X_cursor pirate",
    "ew-resize": "ew_resize h_double_arrow sb_h_double_arrow size_hor 028006030e0e7ebffc7f7070c0600140 "
                 "14fef782d02440884392942c11205230",
    "ns-resize": "ns_resize double_arrow sb_v_double_arrow size_ver v_double_arrow 00008160000006810000408080010102 "
                 "2870a09082c103050810ffdffffe0204",
    "nwse-resize": "nwse_resize bd_double_arrow size_fdiag 38c5dff7c7b8962045400281044508d2 "
                   "c7088f0f3e6c8088236ef8e1e3e70000",
    "nesw-resize": "nesw_resize fd_double_arrow size_bdiag 50585d75b494802d0151028115016902 "
                   "fcf1c3c7cd4491d801f1e1c78f100000",
    "col-resize": "col_resize split_h",
    "row-resize": "row_resize split_v",
    "n-resize": "n_resize top_side",
    "s-resize": "s_resize bottom_side",
    "e-resize": "e_resize right_side",
    "w-resize": "w_resize left_side",
    "ne-resize": "ne_resize top_right_corner",
    "nw-resize": "nw_resize top_left_corner",
    "se-resize": "se_resize bottom_right_corner",
    "sw-resize": "sw_resize bottom_left_corner",
    "up-arrow": "sb_up_arrow",
    "down-arrow": "sb_down_arrow",
    "left-arrow": "sb_left_arrow",
    "right-arrow": "sb_right_arrow",
    "wait": "watch",
    "progress": "left_ptr_watch half-busy 00000000000000020006000e7e9ffc3f 08e8e1c95fe2fc01f976f1e063a24ccd "
                "3ecb610c1bf2410f44200f48c40d3599",
    "not-allowed": "not_allowed circle crossed_circle forbidden 03b6e0fcb3499374a867c041f52298f0 "
                   "03b6e0fcb3499374a867d041f52298f0",
    "no-drop": "no_drop",
    "copy": "08ffe1cb5fe6fc01f906f1c063814ccf 1081e37283d90000800003c07f3ef6bf 6407b0e94181790501fd1e167b474872 "
            "b66166c04f8c3109214a4fbd64a50fc8",
    "alias": "link 0876e1c15ff2fc01f906f1c363074c0f 3085a0e285430894940527032f8b26df 640fb0e74195791501fd1ed57b41487f "
             "a2a266d0498c3104214a47bd64ab0fc8",
    "context-menu": "context_menu 08ffe1e65f80fcfdf9fff11263e74c48",
    "help": "left_ptr_help question_arrow whats_this 5c6cd98b3f3ebcb1f9c7f1c204630408 d9ce0ab605698f320427677b458ad60b",
}


def shape(name: str, ink: str, facet: bool, out: Path, tmp: Path) -> None:
    """One Xcursor file: every size, every frame."""
    lines = []
    for size in SIZES:
        for f in range(FRAMES if name in ANIMATED else 1):
            svg, x, y = draw(name, size, ink, facet, 360 / FRAMES * f)
            png = tmp / ("%s-%d-%02d.png" % (name, size, f))
            subprocess.run(["rsvg-convert", "-o", str(png)], input=svg.encode(), check=True)
            lines.append("%d %d %d %s%s" % (size, x, y, png, " %d" % FRAME_MS if name in ANIMATED else ""))
    subprocess.run(["xcursorgen", "-", str(out / name)], input=("\n".join(lines) + "\n").encode(), check=True)


def build(theme: str, dist: Path) -> None:
    ink, facet = THEMES[theme]
    root = dist / theme
    if root.exists():
        shutil.rmtree(root)
    (root / "cursors").mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="ewe-cursors-") as tmp, ThreadPoolExecutor(os.cpu_count()) as pool:
        for job in [pool.submit(shape, n, ink, facet, root / "cursors", Path(tmp)) for n in SHAPES]:
            job.result()
    for name, others in ALIASES.items():
        for other in others.split():
            (root / "cursors" / other).symlink_to(name)
    (root / "index.theme").write_text(
        "[Icon Theme]\nName=ewe %s %s\nComment=ewe's pointer, %s, for %s\n"
        % ("Facet Spine" if facet else "Delta Sight", ink, ink.lower(), INKS[ink]["ground"]), encoding="utf-8")
    print("%s: %d shapes, %d names" % (root, len(SHAPES), len(list((root / "cursors").iterdir()))))


def main() -> None:
    ap = argparse.ArgumentParser(description="Build ewe's cursor themes.")
    ap.add_argument("--only", choices=THEMES, action="append")
    ap.add_argument("--out", type=Path, default=ROOT / "dist")
    a = ap.parse_args()
    missing = [t for t in ("rsvg-convert", "xcursorgen") if shutil.which(t) is None]
    if missing:
        sys.exit("missing: " + ", ".join(missing))
    for theme in a.only or THEMES:
        build(theme, a.out)


if __name__ == "__main__":
    main()

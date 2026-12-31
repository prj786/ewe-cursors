#!/usr/bin/env python3
"""check.py [dist]: what must be true of the built themes. Exit 1 on the first list of faults."""
import struct
import sys
from pathlib import Path

import build

# what Hyprland and the toolkits ask for: cursor-shape-v1, then the X11 names
NAMES = """default context-menu help pointer progress wait cell crosshair text vertical-text alias copy move no-drop
not-allowed grab grabbing e-resize n-resize ne-resize nw-resize s-resize se-resize sw-resize w-resize ew-resize ns-resize
nesw-resize nwse-resize col-resize row-resize all-scroll zoom-in zoom-out dnd-ask all-resize left_ptr right_side top_side
top_right_corner top_left_corner bottom_side bottom_right_corner bottom_left_corner left_side hand1 hand2 xterm watch
left_ptr_watch fleur sb_h_double_arrow sb_v_double_arrow crossed_circle X_cursor right_ptr center_ptr""".split()


def read(path):
    """[(size, w, h, hot x, hot y, delay, pixels)] of an Xcursor file"""
    b = path.read_bytes()
    assert b[:4] == b"Xcur", path
    head, _, n = struct.unpack_from("<III", b, 4)
    out = []
    for i in range(n):
        _, _, pos = struct.unpack_from("<III", b, head + i * 12)
        hl, _, size, _, w, h, x, y, delay = struct.unpack_from("<9I", b, pos)
        out.append((size, w, h, x, y, delay, struct.unpack_from("<%dI" % (w * h), b, pos + hl)))
    return out


def main():
    dist = Path(sys.argv[1]) if len(sys.argv) > 1 else build.ROOT / "dist"
    bad = []

    def want(ok, *what):
        if not ok:
            bad.append(" ".join(map(str, what)))

    for theme, (ink, _) in build.THEMES.items():
        d = dist / theme / "cursors"
        fill = 0xff000000 | int(build.INKS[ink]["fill"][1:], 16)
        want((dist / theme / "index.theme").is_file(), theme, "has no index.theme")
        for n in NAMES:
            want((d / n).is_file(), theme, "has no", n)
        for link in d.iterdir():
            want(link.exists(), theme, link.name, "points nowhere")
        for name in build.SHAPES:
            pics = read(d / name)
            want(sorted({p[0] for p in pics}) == list(build.SIZES), theme, name, "misses a size")
            if name in build.ANIMATED:
                for s in build.SIZES:
                    turn = [p[5] for p in pics if p[0] == s]
                    want(turn == [build.FRAME_MS] * build.FRAMES, theme, name, s, "does not turn evenly")
            for size, w, h, x, y, _, px in pics:
                here = (theme, name, size)
                want(w == h == size, *here, "is not on its canvas")
                want(x < w and y < h, *here, "has its hot spot outside")
                edge = [px[i] for i in range(w)] + [px[-1 - i] for i in range(w)]
                edge += [px[i * w] for i in range(h)] + [px[i * w + w - 1] for i in range(h)]
                want(max(v >> 24 for v in edge) < 200, *here, "is cut off at the edge")
            if name in ("default", "pointer", "copy", "progress"):
                for size, w, h, x, y, _, px in pics:
                    near = [px[j * w + i] >> 24 for j in range(max(0, y - 1), y + 2) for i in range(max(0, x - 1), min(w, x + 2))]
                    want(max(near) > 200, theme, name, size, "has its hot spot beside the drawing")
        # as tall as other cursors (it was 12 of 24 once), and never a grey line
        size, w, h, x, y, _, px = read(d / "default")[0]
        rows = [j for j in range(h) if any(v >> 24 > 110 for v in px[j * w:(j + 1) * w])]
        want(rows[-1] - rows[0] + 1 >= 16, theme, "the pointer is only", rows[-1] - rows[0] + 1, "px tall at 24")
        for name in ("text", "vertical-text"):
            for size, w, h, x, y, _, px in read(d / name):
                want(px[y * w + x] == fill, theme, name, size, "is not solid on its hot spot: %08x" % px[y * w + x])
    print("\n".join(bad[:40]) or "%d themes, %d shapes, %d sizes: all good" % (len(build.THEMES), len(build.SHAPES), len(build.SIZES)))
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

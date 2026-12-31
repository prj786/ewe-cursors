# ewe-cursors

The cursor themes of the [ewe desktop](https://github.com/prj786/ewe).

![The four themes](docs/pack.png)

| | for a dark scheme | for a light scheme |
|---|---|---|
| **Delta Sight**: flat | `Ewe-White` | `Ewe-Black` |
| **Facet Spine**: every arrowhead has a fold | `Ewe-Facet-White` | `Ewe-Facet-Black` |

## Use them

On ewe (0.62 or newer) they are already installed: **Settings → Keyboard and mouse → Cursor →
Cursor style**. Automatic colour picks white or black with your scheme. The same from a terminal:

```sh
ewe-conf set desktop.cursor.theme delta-sight    # or facet-spine, mocu
```

Anywhere else, build them and copy the folders into `~/.local/share/icons/`. They are plain Xcursor
themes, so any desktop's cursor setting finds them.

## Build

Needs Python, `rsvg-convert` (librsvg) and `xcursorgen` (xorg-xcursorgen).

```sh
python3 build.py    # all four into dist/
python3 check.py    # nothing cut off, no grey lines, every name there
```

## How they are drawn

`build.py` holds the geometry; there are no picture files. The pointer is a 47° head with a floating
tail, and the gap between them is the same 1.80 units all round. The other shapes share it: heads
with a notch, bars that never touch, short hands with a folded thumb.

Every size (24, 30, 36, 48, 60, 72 and 96 px) is drawn for itself rather than scaled. Straight bars are
whole pixels wide and start on a pixel, and the outline is never thinner than one, so the text cursor
is one white column at 24 px and not two grey ones. Up to 30 px the finest details are simplified.

There is no hyprcursor version on purpose: when no theme is named, the hyprcursor library picks the
first one it finds, so installing one could change the pointer of people who never chose it.

## Release

Push a tag `vX.Y.Z-beta`. The workflow builds `ewe-cursor-theme`, checks it and attaches it to the
release; [ewe-repo](https://github.com/prj786/ewe-repo)'s publish puts it in `[ewe]`.

GPL-3.0-or-later.

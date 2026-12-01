"""Screensaver: the company logo as a thick 3D slab, twirling in the terminal.

Logo source, first one found wins:
  1. ~/.deck/logo.png   (a deck's own logo; needs python3-pil)
  2. ~/.deck/logo.txt   (text art: any non-space character is solid)
  3. logo.png next to this file (the CLN logo)
  4. logo.txt next to this file (the CLN logo as text, used without python3-pil)

Check how your logo will look:  python3 twirl.py --check
Run it on its own:              python3 twirl.py
"""
import curses
import math
import os
import sys
import time

import common

RAMP = " .:-=+*#%@"
FPS = 15
DEPTH = 3.2       # camera distance; smaller = stronger perspective
THICK = 0.10      # half-thickness of the slab
SLICES = 5        # layers drawn through the thickness (2 faces + sides)
MASK_COLS = 64    # width a PNG logo is reduced to


def png_to_mask(path, cols=MASK_COLS):
    from PIL import Image  # only needed for PNG logos

    im = Image.open(path).convert("RGBA")
    w, h = im.size
    rows = max(1, round(h / w * cols / 2))  # characters are ~2x taller than wide
    im = im.resize((cols, rows))
    px = im.load()
    alphas = [px[x, y][3] for y in range(rows) for x in range(cols)]
    if min(alphas) < 250:  # transparent background: use the alpha channel
        solid = lambda r, g, b, a: a > 128  # noqa: E731
    else:  # solid background: anything far from the border colour is logo
        border = [px[x, y] for x in range(cols) for y in (0, rows - 1)] + \
                 [px[x, y] for y in range(rows) for x in (0, cols - 1)]
        bg = sum(sum(p[:3]) / 3 for p in border) / len(border)
        solid = lambda r, g, b, a: abs((r + g + b) / 3 - bg) > 60  # noqa: E731
    return ["".join("#" if solid(*px[x, y]) else " " for x in range(cols))
            for y in range(rows)]


def load_mask():
    sources = [os.path.join(common.DATA, "logo.png"), os.path.join(common.DATA, "logo.txt"),
               os.path.join(common.HERE, "logo.png"), os.path.join(common.HERE, "logo.txt")]
    for path in sources:
        if not os.path.exists(path):
            continue
        if path.endswith(".png"):
            try:
                return trim(png_to_mask(path))
            except Exception:
                continue  # PIL missing or bad file: try the next source
        try:
            with open(path, encoding="utf-8") as f:
                lines = trim([line.rstrip("\n") for line in f])
            if lines:
                return lines
        except OSError:
            continue
    return ["#" * 20] * 5


def trim(lines):
    lines = [line.rstrip() for line in lines]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return lines
    lead = min(len(line) - len(line.lstrip()) for line in lines if line.strip())
    return [line[lead:] for line in lines]


class Logo:
    def __init__(self, lines):
        self.mh = len(lines)
        self.mw = max(len(line) for line in lines)
        rows = [line.ljust(self.mw) for line in lines]
        # columns[c][r] is True where the logo is solid
        self.columns = [[rows[r][c] != " " for r in range(self.mh)] for c in range(self.mw)]
        # half-height in the same units as half-width (= 1); text rows are 2x tall
        self.vmax = self.mh * 2 / self.mw


def render(logo, width, height, angle):
    """Return {(row, col): (char, is_face)} for one frame.

    Ray-casts every screen column against each layer of the rotated slab,
    so the picture has no holes at any size or angle.
    """
    ca, sa = math.cos(angle), math.sin(angle)
    k = min(0.38 * width * DEPTH, 0.74 * height * DEPTH / max(logo.vmax, 0.05))
    out, zbuf = {}, {}
    face_b = abs(ca) * 0.85 + 0.15
    side_b = abs(sa) * 0.6 + 0.25
    face_ch = RAMP[min(len(RAMP) - 1, int(face_b * (len(RAMP) - 1) + 0.5))]
    side_ch = RAMP[min(len(RAMP) - 1, int(side_b * (len(RAMP) - 1) + 0.5))]
    half_h = height / 2
    for i in range(SLICES):
        s = -THICK + 2 * THICK * i / (SLICES - 1)
        is_face = i in (0, SLICES - 1)
        ch = face_ch if is_face else side_ch
        for col in range(width):
            px = (col - width / 2) / k
            den = ca + px * sa
            if abs(den) < 1e-6:
                continue
            u = (px * (DEPTH + s * ca) - s * sa) / den   # where this ray hits the layer
            if not -1.0 <= u < 1.0:
                continue
            z = DEPTH - u * sa + s * ca                  # distance from the camera
            if z <= 0.2:
                continue
            column = logo.columns[int((u + 1) * 0.5 * logo.mw)]
            # mask row = slope * screen row + intercept (linear), so loop only the logo's rows
            slope = z * logo.mw / (2 * k)
            r0 = math.ceil((0 - logo.mh / 2) / slope + half_h)
            r1 = int((logo.mh / 2) / slope + half_h)
            for row in range(max(0, r0), min(height, r1 + 1)):
                r = int((row - half_h) * slope + logo.mh / 2)
                if 0 <= r < logo.mh and column[r]:
                    key = (row, col)
                    if z < zbuf.get(key, 1e9):
                        zbuf[key] = z
                        out[key] = (ch, is_face)
    return out


def run(stdscr):
    curses.curs_set(0)
    stdscr.timeout(0)
    logo = Logo(load_mask())
    angle = 0.0
    face_attr = common.color(common.CYAN) | curses.A_BOLD
    side_attr = common.color(common.BLUE) | curses.A_BOLD
    while True:
        start = time.monotonic()
        if stdscr.getch() != -1:
            break
        import net  # imported here: net does not import the screensaver
        if net.HUB.alerts and net.check_alert(stdscr, 0):
            break
        h, w = stdscr.getmaxyx()
        stdscr.erase()
        for (row, col), (ch, is_face) in render(logo, w, h - 1, angle).items():
            common.put(stdscr, row, col, ch, face_attr if is_face else side_attr)
        common.put(stdscr, h - 1, max(0, w - 6), time.strftime("%H:%M"), curses.A_DIM)
        stdscr.refresh()
        angle = (angle + 0.07) % (2 * math.pi)
        time.sleep(max(0.0, 1 / FPS - (time.monotonic() - start)))
    stdscr.timeout(-1)


if __name__ == "__main__":
    if "--check" in sys.argv:
        print("\n".join(load_mask()))
    else:
        import locale
        locale.setlocale(locale.LC_ALL, "")

        def _main(scr):
            common.init_colors(scr)
            run(scr)

        curses.wrapper(_main)

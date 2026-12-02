#!/usr/bin/env python3
"""Scallop-shell clamshell case for the Pi 3 Model B cyberdeck (Bambu Lab A1 mini, 180 mm bed).

Parts (one deck):
  shell.stl  - lid, lower part: holds the 5" screen with the Pi 3 behind it
  cap.stl    - lid, domed top: glues onto the shell (split so neither needs tall supports)
  bezel.stl  - front plate with the screen window; screws into the shell (4x M3 x 8 mm)
  base.stl   - bottom shell: pocket for the mini wireless keyboard
  link.stl   - hinge link bar, print 2
Hinge: 360-degree double hinge. Two link bars join the base (axis A) and the lid
(axis B); both pins are pieces of 1.75 mm filament. The lid stops at about 104
degrees on the links. Laptop mode: links up. Stand mode: links flipped down, the
base lies upside down behind the screen. Two short lock pins hold the links.

Built from signed distance fields + marching cubes, so every shape is a
parameter below: measure your screen/keyboard and re-run if they differ.

    python3 shell_deck.py            # 0.5 mm resolution, writes ./out/*.stl
    python3 shell_deck.py --res 1.0  # quick draft
"""
import argparse
import os
import struct

import numpy as np
from matplotlib.path import Path
from scipy import ndimage
from skimage import measure

from keyboard_outline import KEYBOARD_OUTLINE

# ---------------------------------------------------------------- parameters (mm)
HALF_W = 88.0            # outline half width (176 mm wide)
DEPTH = 148.0            # outline back (y=0, hinge side) to front
BACK_R, FRONT_R = 55.0, 50.0   # rounded corners of the outline
FAN_CENTER = (0.0, -10.0)      # ribs radiate from here, like a real scallop
FAN_R = 158.0                  # radius of the fan-shaped front edge
LOBES = 36                     # 36 -> a rib every 10 degrees
LOBE_DEPTH = 3.5

# lid (z = 0 is the open face, which rests on the base when closed)
LID_RIM_H, LID_PEAK_H, LID_ROUND = 12.0, 50.0, 20.0
DOME_SAG = 6.0          # how much the top curves down toward the edges
RIB_H = 1.8
WALL = 3.0
BEZEL_T = 3.0
CAVITY = dict(cx=0.0, cy=72.0, hx=75.0, hy=48.0, z0=BEZEL_T, z1=BEZEL_T + 34.0, r=16.0)
SCREW_XY = [(-58, 20), (58, 20), (-52, 128), (52, 128)]
SCREW_PILOT_R, SCREW_CLEAR_R = 1.3, 1.7

# screen (Saravati 5" 800x480, board 121.11 x 77.93 mm)
BOARD = (121.11, 77.93)
WINDOW = (116.0, 68.0)          # visible area; measure yours and adjust
WINDOW_OFFSET = (0.0, 0.0)      # shift if the glass is not centered on the board

# base (keyboard 145 x 100 x 20 mm)
BASE_H = 24.0
POCKET = dict(cx=0.0, cy=70.0, hx=74.0, hy=51.5, depth=21.0)   # centre + extents of the keyboard pocket
KB_CLEARANCE = 1.5   # gap around the traced keyboard outline
SCOOP = dict(y=70.0, half=11.0, depth=15.0)   # side scoops: grip + charging cable
PUSH_HOLE_R = 14.0                            # push the keyboard up from below
FLUTE = 1.5

# 360-degree double hinge: base --(axis A)-- link --(axis B)-- lid
KNUCKLE_R, PIN_R = 6.0, 1.0                  # pins: 1.75 mm filament
AXIS_A = (-6.6, -BASE_H + KNUCKLE_R)          # (y, z) base <-> link, flush with the base bottom
AXIS_B = (-6.6, 6.0)                          # (y, z) link <-> lid
HINGE_X, GAP = 56.0, 0.6
LOCK_OFF = 3.6        # lock-pin holes this far from axis A (link locked at 0 or 180 deg)
EAR = dict(r0=6.8, r1=14.0, a0=45.0, a1=108.0)   # lid stop ear: hits the link at about 110 deg

# the lid is printed in two parts that glue together, so neither needs supports
SPLIT_Z = CAVITY["z1"]                        # top of the screen + Pi cavity
TONGUE = dict(w=2.5, h=1.8, clear=0.25)       # locating rim on the shell, recess in the cap


# ---------------------------------------------------------------- helpers
def smin_box2d(px, py, hx, hy, r):
    """Signed distance to a rounded rectangle centered at 0."""
    qx = np.abs(px) - (hx - r)
    qy = np.abs(py) - (hy - r)
    return (np.hypot(np.maximum(qx, 0), np.maximum(qy, 0))
            + np.minimum(np.maximum(qx, qy), 0) - r)


def slab(v, a, b):
    """<= 0 inside a <= v <= b."""
    return np.maximum(a - v, v - b)


def fan_angle(x, y):
    return np.arctan2(x - FAN_CENTER[0], y - FAN_CENTER[1])


def rib(phi):
    return (0.5 + 0.5 * np.cos(LOBES * phi)) ** 2


def outline_sdf(xs, ys):
    """2D signed distance of the shell outline on a fine grid (EDT based)."""
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    inside = (np.abs(X) <= HALF_W) & (Y >= 0) & (Y <= DEPTH)
    for sx in (-1, 1):   # rounded corners
        for cy, r in ((BACK_R, BACK_R), (DEPTH - FRONT_R, FRONT_R)):
            cx = sx * (HALF_W - r)
            in_corner = (sx * X > sx * cx) & (((Y < cy) & (cy == r)) | ((Y > cy) & (cy != r)))
            inside &= ~(in_corner & (np.hypot(X - cx, Y - cy) > r))
    phi = fan_angle(X, Y)
    rr = np.hypot(X - FAN_CENTER[0], Y - FAN_CENTER[1])
    inside &= rr <= FAN_R - LOBE_DEPTH * (0.5 - 0.5 * np.cos(LOBES * phi))
    step = xs[1] - xs[0]
    return (ndimage.distance_transform_edt(~inside) - ndimage.distance_transform_edt(inside)) * step


def poly_sdf(xs, ys, poly):
    """2D signed distance to a polygon (EDT on a fine grid)."""
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    inside = Path(poly).contains_points(np.c_[X.ravel(), Y.ravel()]).reshape(X.shape)
    step = xs[1] - xs[0]
    return (ndimage.distance_transform_edt(~inside) - ndimage.distance_transform_edt(inside)) * step


class Grid:
    def __init__(self, lo, hi, res):
        self.res = res
        self.lo = np.array(lo, float)
        self.axes = [np.arange(l, h + res * 0.5, res) for l, h in zip(lo, hi)]
        fine = res / 2
        fx = np.arange(lo[0] - fine * 4, hi[0] + fine * 5, fine)
        fy = np.arange(lo[1] - fine * 4, hi[1] + fine * 5, fine)
        sd = outline_sdf(fx, fy)
        # sample the fine 2D field at the grid nodes
        ix = np.round((self.axes[0] - fx[0]) / fine).astype(int)
        iy = np.round((self.axes[1] - fy[0]) / fine).astype(int)
        self.d2 = sd[np.ix_(ix, iy)].astype(np.float32)[:, :, None]
        kb = np.array(KEYBOARD_OUTLINE) + (POCKET["cx"], POCKET["cy"])
        self.kb2 = poly_sdf(fx, fy, kb)[np.ix_(ix, iy)].astype(np.float32)[:, :, None]
        X, Y = np.meshgrid(self.axes[0], self.axes[1], indexing="ij")
        self.phi = fan_angle(X, Y).astype(np.float32)[:, :, None]
        self.rr = np.hypot(X - FAN_CENTER[0], Y - FAN_CENTER[1]).astype(np.float32)[:, :, None]
        self.x = self.axes[0].astype(np.float32)[:, None, None]
        self.y = self.axes[1].astype(np.float32)[None, :, None]
        self.z = self.axes[2].astype(np.float32)[None, None, :]


def knuckle_segments(owner):
    """x ranges of the 5 hinge segments: base and lid own 0, 2, 4; the link owns 1 and 3."""
    n = 5
    w = (2 * HINGE_X - (n - 1) * GAP) / n
    segs = []
    for i in range(n):
        a = -HINGE_X + i * (w + GAP)
        if (i % 2 == 1) == (owner == "link"):
            segs.append((a, a + w))
    return segs


def x_segments(x, segs):
    d = None
    for a, b in segs:
        s = slab(x, a, b)
        d = s if d is None else np.minimum(d, s)
    return d


def r_from(g, ax):
    return np.hypot(g.y - ax[0], g.z - ax[1])


def pin_hole(g, ax, r=PIN_R):
    return np.maximum(np.hypot(g.y - ax[0], g.z - ax[1]) - r, slab(g.x, -HINGE_X - 1, HINGE_X + 1))


# ---------------------------------------------------------------- parts
def lid_top(x, y, d_in):
    """Height of the lid's outer surface: a round edge (quarter circle) + a domed top."""
    t = np.minimum(d_in / LID_ROUND, 1.0)
    edge = np.sqrt(np.clip(1 - (1 - t) ** 2, 0, 1))
    sag = DOME_SAG * ((x / HALF_W) ** 2 + ((y - DEPTH / 2) / (DEPTH / 2)) ** 2)
    return LID_RIM_H + (LID_PEAK_H - LID_RIM_H - sag) * edge


def lid_sdf(g):
    d_in = np.maximum(-g.d2, 0)
    ztop = lid_top(g.x, g.y, d_in)
    ztop = ztop + RIB_H * rib(g.phi) * np.clip((d_in - 4) / 10, 0, 1)
    ztop = ztop + 0.25 * np.cos(2 * np.pi * g.rr / 11.0) * np.clip((d_in - 12) / 10, 0, 1)
    s = np.maximum(np.maximum(g.d2, -g.z), g.z - ztop)

    # recess for the bezel plate, and the cavity for screen + Pi
    s = np.maximum(s, -np.maximum(g.d2 + WALL, g.z - BEZEL_T))
    c = CAVITY
    cav = np.maximum(smin_box2d(g.x - c["cx"], g.y - c["cy"], c["hx"], c["hy"], c["r"]),
                     slab(g.z, c["z0"] - 1, c["z1"]))
    s = np.maximum(s, -cav)

    # screw pilots, power-cable slot (left side), roof vents
    for sx, sy in SCREW_XY:
        s = np.maximum(s, -np.maximum(np.hypot(g.x - sx, g.y - sy) - SCREW_PILOT_R, g.z - 14))
    for side in (-1, 1):   # cable slots on both sides
        slot = np.maximum(np.maximum(slab(side * g.x, c["hx"] - 1, HALF_W + 5), slab(g.y, 55, 85)),
                          slab(g.z, 8, 20))
        s = np.maximum(s, -slot)
    for ang in np.radians([-20, -10, 0, 10, 20]):
        ux, uy = np.sin(ang), np.cos(ang)
        px, py = g.x - FAN_CENTER[0], g.y - FAN_CENTER[1]
        along = px * ux + py * uy
        perp = np.abs(-px * uy + py * ux)
        vent = np.maximum(np.maximum(perp - 1.2, slab(along, 44, 70)), slab(g.z, c["z1"] - 2, 80))
        s = np.maximum(s, -vent)

    # pearl grip on the front
    pearl = np.sqrt(g.x ** 2 + (g.y - (DEPTH - 1)) ** 2 + (g.z - 7.0) ** 2) - 6.0
    s = np.minimum(s, pearl)

    # hinge knuckles at axis B (lid owns segments 0, 2, 4)
    by, bz = AXIS_B
    prof = np.minimum(r_from(g, AXIS_B) - KNUCKLE_R,
                      np.maximum(slab(g.y, by, 8.0), slab(g.z, 0, bz + KNUCKLE_R)))
    s = np.minimum(s, np.maximum(prof, x_segments(g.x, knuckle_segments("lid"))))
    # stop ear in the link segments: rests on the link bar when the lid is ~110 deg open
    ang = np.degrees(np.arctan2(g.z - bz, g.y - by))
    e = EAR
    ear = np.maximum(slab(r_from(g, AXIS_B), e["r0"], e["r1"]), slab(ang, e["a0"], e["a1"]))
    ear = np.maximum(ear, x_segments(g.x, knuckle_segments("link")))
    s = np.minimum(s, ear)
    s = np.maximum(s, -pin_hole(g, AXIS_B))
    return s


def cap_region(g):
    """Everything above the split plane where the dome is at least 0.8 mm thick."""
    d_in = np.maximum(-g.d2, 0)
    return np.maximum(SPLIT_Z - g.z, (SPLIT_Z + 0.8) - lid_top(g.x, g.y, d_in))


def cav2(g):
    c = CAVITY
    return smin_box2d(g.x - c["cx"], g.y - c["cy"], c["hx"], c["hy"], c["r"])


def shell_sdf(g):
    """Lid, lower part: printed bezel-face down."""
    s = np.maximum(lid_sdf(g), -cap_region(g))
    t = TONGUE
    tongue = np.maximum(slab(cav2(g), 0, t["w"]), slab(g.z, SPLIT_Z - 1, SPLIT_Z + t["h"]))
    return np.minimum(s, tongue)


def cap_sdf(g):
    """Lid, domed top: printed flat side down."""
    s = np.maximum(lid_sdf(g), cap_region(g))
    t = TONGUE
    recess = np.maximum(slab(cav2(g), -t["clear"], t["w"] + t["clear"]),
                        slab(g.z, SPLIT_Z - 1, SPLIT_Z + t["h"] + 0.2))
    return np.maximum(s, -recess)


def base_sdf(g):
    d2 = g.d2 + FLUTE * (1 - rib(g.phi)) * np.clip(-g.z / BASE_H, 0, 1)   # flutes cut inward
    r = 9.0
    e = d2 + r
    f = (-BASE_H + r) - g.z
    body = np.hypot(np.maximum(e, 0), np.maximum(f, 0)) + np.minimum(np.maximum(e, f), 0) - r
    s = np.maximum(body, g.z)

    p = POCKET
    pocket = np.maximum(g.kb2 - KB_CLEARANCE, slab(g.z, -p["depth"], 5))   # follows the keyboard
    s = np.maximum(s, -pocket)
    notch = np.maximum(np.hypot(g.x, g.y - (p["cy"] + p["hy"])) - 13.0, slab(g.z, -13, 5))
    s = np.maximum(s, -notch)
    # side scoops: U-shaped cuts through both side walls (fingers + charging cable)
    sc = SCOOP
    u_bottom = -sc["depth"] + sc["half"]
    u = np.minimum(np.maximum(np.abs(g.y - sc["y"]) - sc["half"], u_bottom - g.z),
                   np.hypot(g.y - sc["y"], g.z - u_bottom) - sc["half"])
    u = np.maximum(np.maximum(u, g.z - 5), slab(np.abs(g.x), p["hx"] - 12, HALF_W + 10))
    s = np.maximum(s, -u)
    # push-up hole through the floor
    s = np.maximum(s, -np.maximum(np.hypot(g.x - p["cx"], g.y - p["cy"]) - PUSH_HOLE_R,
                                   slab(g.z, -BASE_H - 2, -p["depth"] + 1)))

    # knuckles at axis A (base owns segments 0, 2, 4), flush with the bottom
    ay, az = AXIS_A
    web = np.maximum(slab(g.y, ay, 8.0), slab(g.z, -BASE_H, -10.0))
    prof = np.minimum(r_from(g, AXIS_A) - KNUCKLE_R, web)
    s = np.minimum(s, np.maximum(prof, x_segments(g.x, knuckle_segments("base"))))
    s = np.maximum(s, -pin_hole(g, AXIS_A))
    # lock-pin holes in the two outer knuckles (link at 0 deg -> upper hole, 180 deg -> lower)
    outer = x_segments(g.x, [(-HINGE_X - 1, knuckle_segments("base")[0][1]),
                             (knuckle_segments("base")[-1][0], HINGE_X + 1)])
    for dz in (LOCK_OFF, -LOCK_OFF):
        s = np.maximum(s, -np.maximum(np.hypot(g.y - ay, g.z - (az + dz)) - PIN_R, outer))
    return s


def link_sdf(g, segs=None):
    """Two identical bars joining axis A (base) and axis B (lid)."""
    (ay, az), (by, bz) = AXIS_A, AXIS_B
    t = np.clip((g.z - az) / (bz - az), 0, 1)          # A and B share y
    bar = np.hypot(g.y - ay, g.z - (az + t * (bz - az))) - KNUCKLE_R
    s = np.maximum(bar, x_segments(g.x, segs or knuckle_segments("link")))
    s = np.maximum(s, -pin_hole(g, AXIS_A))
    s = np.maximum(s, -pin_hole(g, AXIS_B))
    s = np.maximum(s, -pin_hole(g, (ay, az + LOCK_OFF)))
    return s


def bezel_sdf(g):
    """Printed face-down: z = 0 is the outside face."""
    plate = np.maximum(g.d2 + WALL + 0.25, slab(g.z, 0, BEZEL_T))
    c = CAVITY
    wx, wy = WINDOW
    win = smin_box2d(g.x - c["cx"] - WINDOW_OFFSET[0], g.y - c["cy"] - WINDOW_OFFSET[1],
                     wx / 2, wy / 2, 1.0)
    s = np.maximum(plate, -win)
    bx, by = BOARD
    inner = smin_box2d(g.x - c["cx"], g.y - c["cy"], bx / 2 + 1.2, by / 2 + 1.2, 1.0)
    outer = smin_box2d(g.x - c["cx"], g.y - c["cy"], bx / 2 + 3.6, by / 2 + 3.6, 2.0)
    frame = np.maximum(np.maximum(outer, -inner), slab(g.z, BEZEL_T - 0.5, BEZEL_T + 3.0))
    s = np.minimum(s, frame)
    for sx, sy in SCREW_XY:
        s = np.maximum(s, -(np.hypot(g.x - sx, g.y - sy) - SCREW_CLEAR_R))
    return s


_Y0 = AXIS_A[0] - KNUCKLE_R - 2
_SEG1 = knuckle_segments("link")[0]
PARTS = {
    "lid": (lid_sdf, (-HALF_W - 4, _Y0, -1.0), (HALF_W + 4, DEPTH + 8, LID_PEAK_H + RIB_H + 3)),
    "shell": (shell_sdf, (-HALF_W - 4, _Y0, -1.0), (HALF_W + 4, DEPTH + 8, LID_PEAK_H + RIB_H + 3)),
    "cap": (cap_sdf, (-HALF_W - 4, -2.0, SPLIT_Z - 2), (HALF_W + 4, DEPTH + 8, LID_PEAK_H + RIB_H + 3)),
    "base": (base_sdf, (-HALF_W - 4, _Y0, -BASE_H - 1), (HALF_W + 4, DEPTH + 3, 2.0)),
    "link": (link_sdf, (-HINGE_X - 1, _Y0, AXIS_A[1] - KNUCKLE_R - 1),
             (HINGE_X + 1, AXIS_A[0] + KNUCKLE_R + 1, AXIS_B[1] + KNUCKLE_R + 1)),
    "link1": (lambda g: link_sdf(g, [_SEG1]), (_SEG1[0] - 1, _Y0, AXIS_A[1] - KNUCKLE_R - 1),
              (_SEG1[1] + 1, AXIS_A[0] + KNUCKLE_R + 1, AXIS_B[1] + KNUCKLE_R + 1)),
    "bezel": (bezel_sdf, (-HALF_W, -2, -1.0), (HALF_W, DEPTH + 2, BEZEL_T + 4)),
}
# files to print, and how each is turned to lie on the bed (rotations only)
PRINT = {
    "shell": lambda v: v,
    "cap": lambda v: v,                                      # flat side already down
    "base": lambda v: v,
    "link": lambda v: np.c_[v[:, 1], v[:, 2], v[:, 0]],     # bar lies flat
    "bezel": lambda v: v,
}
PRINT_PART = {"link": "link1"}


# ---------------------------------------------------------------- meshing + STL
def mesh(name, res):
    fn, lo, hi = PARTS[name]
    g = Grid(lo, hi, res)
    vol = fn(g).astype(np.float32)
    vol[vol == 0] = 1e-4   # exact zeros on grid nodes give marching-cubes holes
    vol[0, :, :] = vol[-1, :, :] = vol[:, 0, :] = vol[:, -1, :] = vol[:, :, 0] = vol[:, :, -1] = 1.0
    verts, faces, _, _ = measure.marching_cubes(vol, 0.0, spacing=(res,) * 3,
                                                gradient_direction="ascent")
    verts += g.lo
    faces = faces[:, ::-1].copy()   # outward-facing normals for slicers
    return verts, faces, g, vol


def write_stl(path, verts, faces):
    tri = verts[faces]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    data = np.zeros(len(faces), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    data["n"], data["v"] = n, tri
    with open(path, "wb") as f:
        f.write(b"CLN scallop cyberdeck".ljust(80, b" "))
        f.write(struct.pack("<I", len(faces)))
        f.write(data.tobytes())


def check(verts, faces):
    e = np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), axis=1)
    _, counts = np.unique(e, axis=0, return_counts=True)
    tri = verts[faces]
    vol = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6
    return dict(watertight=bool(np.all(counts == 2)), volume_cm3=round(float(vol) / 1000, 1),
                size_mm=tuple(float(v) for v in np.round(verts.max(0) - verts.min(0), 1)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--res", type=float, default=0.5)
    ap.add_argument("--out", default="out")
    ap.add_argument("--parts", default="shell,cap,base,link,bezel")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for name in a.parts.split(","):
        v, f, _, _ = mesh(PRINT_PART.get(name, name), a.res)
        v = PRINT[name](v)
        v = v - v.min(0) + [0, 0, 0]
        write_stl(os.path.join(a.out, f"{name}.stl"), v, f)
        print(name, len(f), "triangles", check(v, f))

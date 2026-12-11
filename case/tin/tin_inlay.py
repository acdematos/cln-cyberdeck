"""Inlay that turns a metal lunch tin into the deck's case (Bambu Lab A1 mini).

Parts (one deck):
  deck_plate.stl  - plate near the top of the tin; the 5" HDMI Display-B screen sits in a
                    pocket on it, cables drop through a slot beside it. Print top face up.
  leg.stl         - print 4: stand the plate on the tin's floor (peg on top, into the plate).
  pi_tray.stl     - sits on the tin's floor under the plate; pegs go through the Pi 3's
                    corner holes, so the Pi never touches the metal.
  fit_test.stl    - 1 mm outline of the plate: print it first (5 min) and try it in the tin.

All sizes in mm. Tin sizes are estimates from photos: change TIN_* if the fit test is off.
"""
import os
import sys

import numpy as np
from skimage import measure

sys.path.insert(0, "/home/claude/case")
from shell_deck import smin_box2d, slab, write_stl  # noqa: E402

# ---- the tin (estimated: measure and adjust) -------------------------------------
TIN_FLOOR = (153.0, 100.0)    # inside the bottom tray
TIN_DEPTH = 70.0              # floor to rim

# ---- the plate ----------------------------------------------------------------------
PLATE = dict(w=172.0, d=120.0, r=14.0, t=5.0)     # outline: ~5 mm clear of the tin walls
PLATE_TOP = 58.0              # height of the plate's top face above the floor (glass ends ~6 mm below the rim)

# ---- 5" HDMI Display-B (MPI5001): 121.11 x 95.24 overall (with its 4 corner ears) ----
SCREEN = dict(w=121.11, d=95.24, cx=-12.0, cy=0.0)  # shifted left: its ports are on the right side
POCKET_CLEAR, POCKET_DEPTH = 0.6, 1.2
WINDOW = dict(w=108.0, d=62.0, r=4.0)               # opening under the screen's back for its parts
CABLE_SLOT = dict(x0=52.0, x1=66.0, hy=30.0, r=4.0)  # HDMI + USB cables go down here
FINGER = dict(x=77.0, y=0.0, r=6.5)               # lift the plate out to reach the Pi
# screw holes for the screen's 4 corner ears: 113.11 x 85.92 apart (MPI5001 drawing),
# M2.5 screw from the top, M2.5 nut in a hex trap underneath
SCREEN_HOLES = (113.11, 85.92)
SCREW_R, NUT_AF, NUT_DEPTH = 1.5, 5.2, 2.3       # plain hole: the thread only ever grips the metal nut
BOSS_R, BOSS_H = 4.6, 3.0                         # thick plastic around each nut, under the plate

# ---- legs ---------------------------------------------------------------------------
LEG_XY = [(-40.0, -42.0), (20.0, -42.0), (-40.0, 42.0), (20.0, 42.0)]  # on the floor tray, well clear of the screws
LEG_R, PEG_R, PEG_H, HOLE_R, HOLE_H = 5.0, 2.8, 2.0, 3.0, 2.2
LEG_H = PLATE_TOP - PLATE["t"]

# ---- Raspberry Pi 3 Model B: 85 x 56 board, holes 58 x 49 apart, 3.5 mm from the edge --
PI = dict(w=85.0, d=56.0)
PI_HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]
TRAY = dict(w=93.0, d=64.0, r=5.0, t=2.0)
STANDOFF_R, STANDOFF_H, PIN_R, PIN_H = 3.0, 3.0, 1.15, 4.0

RES = 0.35


def grid(lo, hi, res=RES):
    xs = [np.arange(lo[i], hi[i] + res, res) for i in range(3)]
    X, Y, Z = np.meshgrid(*xs, indexing="ij")
    return X, Y, Z, np.array(lo, float), res


def disc(X, Y, cx, cy, r):
    return np.hypot(X - cx, Y - cy) - r


def screw_xy():
    s, (dx, dy) = SCREEN, SCREEN_HOLES
    return [(s["cx"] + sx * dx / 2, s["cy"] + sy * dy / 2) for sx in (-1, 1) for sy in (-1, 1)]


def hexagon(px, py, apothem):
    """Flat-sided hexagon (a nut seen from above), flats facing +-y."""
    px, py = np.abs(px), np.abs(py)
    return np.maximum(py, px * 0.8660254 + py * 0.5) - apothem


def plate_sdf(X, Y, Z):
    p, s = PLATE, SCREEN
    s2 = smin_box2d(X, Y, p["w"] / 2, p["d"] / 2, p["r"])
    v = np.maximum(s2, slab(Z, 0, p["t"]))
    # screen pocket (ears included) on the top face
    pocket = smin_box2d(X - s["cx"], Y - s["cy"], s["w"] / 2 + POCKET_CLEAR, s["d"] / 2 + POCKET_CLEAR, 1.5)
    v = np.maximum(v, -np.maximum(pocket, slab(Z, p["t"] - POCKET_DEPTH, p["t"] + 1)))
    # window under the screen
    w = WINDOW
    v = np.maximum(v, -smin_box2d(X - s["cx"], Y - s["cy"], w["w"] / 2, w["d"] / 2, w["r"]))
    # cable slot and finger hole
    c = CABLE_SLOT
    v = np.maximum(v, -smin_box2d(X - (c["x0"] + c["x1"]) / 2, Y, (c["x1"] - c["x0"]) / 2, c["hy"], c["r"]))
    v = np.maximum(v, -disc(X, Y, FINGER["x"], FINGER["y"], FINGER["r"]))
    # screen screws: through hole + hex nut trap from underneath
    for hx, hy in screw_xy():
        v = np.maximum(v, -disc(X, Y, hx, hy, SCREW_R))
        v = np.maximum(v, -np.maximum(hexagon(X - hx, Y - hy, NUT_AF / 2), slab(Z, -1, NUT_DEPTH)))
    # blind holes underneath for the legs' pegs
    for lx, ly in LEG_XY:
        v = np.maximum(v, -np.maximum(disc(X, Y, lx, ly, HOLE_R), slab(Z, -1, HOLE_H)))
    return v


def fit_test_sdf(X, Y, Z):
    p, sc = PLATE, SCREEN
    s2 = smin_box2d(X, Y, p["w"] / 2, p["d"] / 2, p["r"])
    ring = np.maximum(s2, -(s2 + 3.0))
    pk = smin_box2d(X - sc["cx"], Y - sc["cy"], sc["w"] / 2 + POCKET_CLEAR, sc["d"] / 2 + POCKET_CLEAR, 1.5)
    ring = np.minimum(ring, np.maximum(pk, -(pk + 1.6)))                       # where the screen goes
    ring = np.minimum(ring, np.maximum(np.abs(Y) - 1.5, np.abs(X) - p["w"] / 2))  # bar joining the two
    for hx, hy in screw_xy():                                                  # screw holes to check
        ring = np.minimum(ring, np.maximum(disc(X, Y, hx, hy, 3.2), -disc(X, Y, hx, hy, SCREW_R)))
    ring = np.maximum(ring, -np.minimum.reduce([disc(X, Y, hx, hy, SCREW_R) for hx, hy in screw_xy()]))
    return np.maximum(ring, slab(Z, 0, 1.0))


def leg_sdf(X, Y, Z):
    body = np.maximum(disc(X, Y, 0, 0, LEG_R), slab(Z, 0, LEG_H))
    peg = np.maximum(disc(X, Y, 0, 0, PEG_R), slab(Z, LEG_H - 0.1, LEG_H + PEG_H))
    return np.minimum(body, peg)


def tray_sdf(X, Y, Z):
    t = TRAY
    v = np.maximum(smin_box2d(X, Y, t["w"] / 2, t["d"] / 2, t["r"]), slab(Z, 0, t["t"]))
    for hx, hy in PI_HOLES:
        x, y = hx - PI["w"] / 2, hy - PI["d"] / 2
        so = np.maximum(disc(X, Y, x, y, STANDOFF_R), slab(Z, t["t"] - 0.1, t["t"] + STANDOFF_H))
        pin = np.maximum(disc(X, Y, x, y, PIN_R), slab(Z, t["t"] + STANDOFF_H - 0.1, t["t"] + STANDOFF_H + PIN_H))
        v = np.minimum(v, np.minimum(so, pin))
    return v


PARTS = {
    "deck_plate": (plate_sdf, (-PLATE["w"] / 2 - 2, -PLATE["d"] / 2 - 2, -1), (PLATE["w"] / 2 + 2, PLATE["d"] / 2 + 2, PLATE["t"] + 1)),
    "fit_test": (fit_test_sdf, (-PLATE["w"] / 2 - 2, -PLATE["d"] / 2 - 2, -1), (PLATE["w"] / 2 + 2, PLATE["d"] / 2 + 2, 2)),
    "leg": (leg_sdf, (-LEG_R - 2, -LEG_R - 2, -1), (LEG_R + 2, LEG_R + 2, LEG_H + PEG_H + 1)),
    "pi_tray": (tray_sdf, (-TRAY["w"] / 2 - 2, -TRAY["d"] / 2 - 2, -1),
                (TRAY["w"] / 2 + 2, TRAY["d"] / 2 + 2, TRAY["t"] + STANDOFF_H + PIN_H + 1)),
}


def mesh(name, res=RES):
    fn, lo, hi = PARTS[name]
    X, Y, Z, lo, res = grid(lo, hi, res)
    vol = fn(X, Y, Z).astype(np.float32)
    vol[vol == 0] = 1e-4
    v, f, _, _ = measure.marching_cubes(vol, 0.0, spacing=(res, res, res))
    v = v + lo
    v[:, 2] -= v[:, 2].min()             # sit on the bed
    return v, f


def check(v, f):
    t = v[f]
    vol = np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    _, c = np.unique(e, axis=0, return_counts=True)
    return dict(size=np.round(v.max(0) - v.min(0), 1).tolist(), volume_cm3=round(vol / 1000, 1),
                watertight=bool((c == 2).all()))


# ================= one-print version: plate + legs in one piece, Pi tray beside it =================
# The plate prints upside down (screen side on the bed, legs pointing up), so nothing needs supports.
# The screen is located by its 4 screws, so there's no pocket. Everything fits the 180 x 180 bed.
BED = 180.0
SMALL_TRAY = dict(w=66.0, d=54.0, r=4.0, t=2.0)       # just under the Pi's 4 holes
SMALL_STANDOFF_R = 2.8


def bgrid(lo, hi, res):
    """Broadcastable float32 axes (saves memory compared with a full meshgrid)."""
    ax = [np.arange(lo[i], hi[i] + res, res, dtype=np.float32) for i in range(3)]
    return ax[0][:, None, None], ax[1][None, :, None], ax[2][None, None, :], np.array(lo, float)


# The Pi is mounted on the back of the screen, so screen + Pi drop in as one unit:
# one opening under the screen for the Pi (inside the 4 screw bosses), widened on the
# right where the cables from the screen's side plugs go down.
OPEN_MAIN = dict(x0=-62.0, x1=38.0, hy=36.0, r=5.0)
OPEN_CABLES = dict(x0=30.0, x1=62.0, hy=30.0, r=5.0)


def opening(X, Y):
    a, b = OPEN_MAIN, OPEN_CABLES
    m = smin_box2d(X - (a["x0"] + a["x1"]) / 2, Y, (a["x1"] - a["x0"]) / 2, a["hy"], a["r"])
    c = smin_box2d(X - (b["x0"] + b["x1"]) / 2, Y, (b["x1"] - b["x0"]) / 2, b["hy"], b["r"])
    return np.minimum(m, c)


def plate_legs_sdf(X, Y, Z):
    """Plate face down at z 0..t, legs up to z t+LEG_H. Mirror-symmetric in y, so flipping is safe."""
    p, s, t = PLATE, SCREEN, PLATE["t"]
    v = np.maximum(smin_box2d(X, Y, p["w"] / 2, p["d"] / 2, p["r"]), slab(Z, 0, t))
    v = np.maximum(v, -opening(X, Y))
    v = np.maximum(v, -disc(X, Y, FINGER["x"], FINGER["y"], FINGER["r"]))
    for lx, ly in LEG_XY:                       # legs grow up from the plate's underside
        v = np.minimum(v, np.maximum(disc(X, Y, lx, ly, LEG_R), slab(Z, t - 0.5, t + LEG_H)))
    top = t + BOSS_H                            # bosses under the screw holes (they point up while printing)
    for hx, hy in screw_xy():
        v = np.minimum(v, np.maximum(disc(X, Y, hx, hy, BOSS_R), slab(Z, t - 0.5, top)))
    for hx, hy in screw_xy():                   # plain screw hole + hex nut pocket at the boss's end
        v = np.maximum(v, -disc(X, Y, hx, hy, SCREW_R))
        v = np.maximum(v, -np.maximum(hexagon(X - hx, Y - hy, NUT_AF / 2), slab(Z, top - NUT_DEPTH, top + 1)))
    return v


def small_tray_sdf(X, Y, Z):
    t = SMALL_TRAY
    v = np.maximum(smin_box2d(X, Y, t["w"] / 2, t["d"] / 2, t["r"]), slab(Z, 0, t["t"]))
    mx = sum(h[0] for h in PI_HOLES) / 4          # the Pi's holes sit towards one end of the board,
    my = sum(h[1] for h in PI_HOLES) / 4          # so centre the small tray on the holes
    for hx, hy in PI_HOLES:
        x, y = hx - mx, hy - my
        so = np.maximum(disc(X, Y, x, y, SMALL_STANDOFF_R), slab(Z, t["t"] - 0.1, t["t"] + STANDOFF_H))
        pin = np.maximum(disc(X, Y, x, y, PIN_R), slab(Z, t["t"] + STANDOFF_H - 0.1, t["t"] + STANDOFF_H + PIN_H))
        v = np.minimum(v, np.minimum(so, pin))
    return v


def mesh_fn(fn, lo, hi, res):
    X, Y, Z, lo = bgrid(lo, hi, res)
    vol = fn(X, Y, Z).astype(np.float32)
    vol[vol == 0] = 1e-4
    v, f, _, _ = measure.marching_cubes(vol, 0.0, spacing=(res, res, res))
    return v + lo, f


def one_print(res=0.4):
    """The plate with its legs, centred on the 180 x 180 bed (the Pi rides on the screen's back)."""
    p = PLATE
    v, f = mesh_fn(plate_legs_sdf, (-p["w"] / 2 - 1, -p["d"] / 2 - 1, -1), (p["w"] / 2 + 1, p["d"] / 2 + 1, p["t"] + LEG_H + BOSS_H + 1), res)
    v = v + [BED / 2, BED / 2, 0]
    v[:, 2] -= v[:, 2].min()
    return v, f, (v, f, None, None)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "out"
    os.makedirs(out, exist_ok=True)
    v, f = mesh("fit_test")
    write_stl(os.path.join(out, "fit_test.stl"), v, f)
    print("fit_test", check(v, f))
    v, f, (v1, f1, v2, f2) = one_print()
    write_stl(os.path.join(out, "deck_inlay_one_print.stl"), v, f)
    print("plate+legs", check(v1, f1))
    print("whole print fits", np.round(v.min(0), 1).tolist(), "to", np.round(v.max(0), 1).tolist())

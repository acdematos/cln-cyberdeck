# Scallop clamshell case (Bambu Lab A1 mini)

A rounded seashell-style clamshell for the Pi 2 cyberdeck. The lid is a domed, fluted scallop that holds the 5" screen with the Pi 2 behind it. The base holds the mini wireless keyboard, which lifts out.

![modes](preview/modes.png)

## 360° double hinge: laptop mode and stand mode

Two small link bars join the base and the lid, with a filament pin at each end. The lid can therefore flip all the way round:

- **Laptop:** links pointing up, lid open. The lid stops by itself at about 104°.
- **Stand:** links flipped down, base upside down on the table behind the screen. The screen stands up and leans back about 14°. Its weight sits 30–45 mm inside the base's footprint, so it can't tip over. Take the keyboard out and use it in front.

Two short **lock pins** hold the links in either mode. To switch modes, pull both lock pins out, swing the links round, and push the pins back in. Without the lock pins, the screen falls back in laptop mode.

## Parts: 6 prints per deck, none with tall supports

| File | Print | Size (mm) | Orientation | Supports |
|---|---|---|---|---|
| `shell.stl` | 1 | 176 × 166 × 39 | as exported (screen side down) | **build plate only**: just the 3 mm ledge the bezel sits on |
| `cap.stl` | 1 | 161 × 133 × 15 | as exported (flat side down) | no |
| `base.stl` | 1 | 176 × 161 × 24 | as exported (flat bottom down) | no |
| `link.stl` | **2** | 36 × 22 × 12 | as exported (lying flat) | no |
| `bezel.stl` | 1 | 170 × 142 × 6 | as exported (outside face down) | no |

The lid is now two pieces, the **shell** and the domed **cap**, which glue together. The old one-piece lid needed tree supports under the whole flat cavity roof, 37 mm tall. That was most of its 9 hours. Split at the roof, neither piece needs that, and the dome is 4 mm lower. Plastic for the whole lid is down from about 534 cm³ to 459 cm³ (solid volume).

All parts fit the A1 mini's 180 × 180 mm bed. **Turn off skirt and brim.** The links, bezel and cap can share a plate.

## Fast print settings (PLA)

- **0.24 mm layers** (Bambu "0.24mm Draft"): about 17% fewer layers than 0.2 mm, still smooth on a curved shell
- 2 walls, 10% gyroid infill, 4 top and 3 bottom layers
- Links: 4 walls and 40% infill, because they carry the screen's weight
- Supports, for the shell only: tree (auto), **On build plate only**. Everything else: supports off.
- Check Bambu Studio's time estimate for each plate before starting.

## Hardware per deck

- 4 × M3 × 8 mm screws (they cut their own thread in the shell)
- 1.75 mm filament for pins: 2 × 115 mm (hinge pins), 2 × 50 mm (lock pins)
- Superglue (CA) or plastic glue for the cap
- A bit of foam to stop the Pi rattling behind the screen

## Assembly

1. **Glue the cap onto the shell.** The rim on top of the shell fits the groove under the cap. Use a thin line of glue and clamp it for a few minutes. You never need to open the cap again, because you reach the Pi from the screen side.
2. Put the 5" screen (already on the Pi 2, with the HDMI cable, Wi-Fi dongle and keyboard receiver plugged in) face down onto the bezel's frame.
3. Lower the lid over it and route the power cable out through the slot on either side.
4. Turn it over and screw the bezel on with the 4 M3 screws.
5. **Hinge:** lay the two links in the gaps between the base's knuckles, and push a 115 mm filament pin through the lower holes (base + links). Do the same for the lid's knuckles and the links' upper holes. Melt the pin ends slightly so they can't slide out.
6. **Lock pins:** with the links pointing straight up, push a 50 mm filament piece into the small hole above the main pin on each outer knuckle of the base. It goes through the base knuckle and the link and stops at the middle knuckle. Bend the last 5 mm into a little hook so it's easy to pull out. In stand mode, the same pins go into the holes below the main pin.
7. Drop the keyboard into the base. To take it out, grip it at the side scoops or push it up through the hole underneath. To charge it in place, run the cable through a side scoop.

## Adjusting it

Everything is a parameter at the top of `shell_deck.py`. The keyboard outline is in `keyboard_outline.py`; once you have the keyboard, you can re-trace it from your own top-down photo. Measure your screen's visible glass area and set `WINDOW` and `WINDOW_OFFSET`; the default assumes the glass is centred on the board. `EAR` sets the lid's stop angle. Then rebuild:

```
pip install numpy scipy scikit-image
python3 shell_deck.py            # writes out/shell.stl, cap.stl, base.stl, link.stl, bezel.stl
```

`--res 1.0` gives a fast draft; the default 0.5 mm is the print resolution.

## Checked so far

- All meshes are watertight and fit 180 × 180 mm.
- Hinge simulated in 3D: the lid closes flush, opens to about 104° and stops on the links. The links swing from up to down with the lid open without touching the base. The links can't fold forward into the base.
- In stand mode the screen leans back about 14°, and its centre of mass sits over the base.
- The screen + Pi cavity is still 150 × 96 × 34 mm (the stack is about 30 mm). The keyboard pocket follows the traced outline, 21 mm deep (keyboard 145 × 100 × 20).

Not yet test-printed: check the screen window position, the hinge fit and the lock pins on your first print.

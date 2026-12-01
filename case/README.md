# Scallop clamshell case (Bambu Lab A1 mini)

A seashell-style clamshell for the Pi 2 cyberdeck. The lid is a fluted scallop that holds the 5" screen with the Pi 2 behind it. The base holds the mini wireless keyboard. A filament-pin hinge stops the lid at about 105° open.

| Part | Size (mm) | Print orientation | Supports |
|---|---|---|---|
| `lid.stl` | 176 × 166 × 52 | open face down (as exported) | yes, tree (auto), for the inside of the dome |
| `base.stl` | 176 × 176 × 36 | flat bottom down (as exported) | no |
| `bezel.stl` | 170 × 142 × 6 | outside face down (as exported) | no |

All three fit the A1 mini's 180 × 180 mm bed one at a time. The base is close to the edge, so **turn off skirt and brim**.

## Print settings (PLA)

- 0.2 mm layers, 3 walls, 15% gyroid infill
- Colour idea: lid in pearl or silk white/pink, base and bezel in black to match the keyboard
- Print the **bezel first**. It's small, so you can check that the screen sits in its frame before printing the big parts.

## Hardware

- 4 × M3 × 8 mm screws (they cut their own thread in the lid)
- About 115 mm of 1.75 mm filament as the hinge pin
- A bit of foam to stop the Pi rattling behind the screen

## Assembly

1. Put the 5" screen (already on the Pi 2, with the HDMI U-adapter, Wi-Fi dongle and keyboard receiver plugged in) face down onto the bezel's frame.
2. Lower the lid over it and route the power cable out through the slot on the left side.
3. Turn it over and screw the bezel on with the 4 M3 screws.
4. Put the keyboard in the base. The notch at the front lets you lift it out to charge it.
5. Line up the hinge knuckles and push the filament pin through. Trim it, then melt the ends slightly so it can't slide out.

## Adjusting it

Everything is a parameter at the top of `shell_deck.py`. Measure your screen's visible glass area and set `WINDOW` and `WINDOW_OFFSET`; the default assumes the glass is centred on the board. Then rebuild:

```
pip install numpy scipy scikit-image
python3 shell_deck.py            # writes out/lid.stl, out/base.stl, out/bezel.stl
```

`--res 1.0` gives a fast draft; the default 0.5 mm is the print resolution.

## Checked so far

- All three meshes are watertight and fit 180 × 180 mm.
- The lid closes flush on the base, swings freely to about 104°, then rests on the base's rear "ears".
- The screen + Pi cavity is 150 × 96 × 40 mm, and the keyboard pocket is 147 × 102 × 21 mm (keyboard 145 × 100 × 20).

Not yet test-printed: check the screen window position and hinge fit on your first print.

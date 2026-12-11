# Tin deck inlay (5" HDMI Display-B + Raspberry Pi 3 Model B)

Turns the green metal lunch tin into the deck's case. The screen screws onto a plate near the top of the tin, which stands on four legs; the Pi sits on a small tray on the tin's floor, underneath it.

## Print: 2 jobs on the Bambu Lab A1 mini (PLA, no supports)

| File | What it is |
|---|---|
| `fit_test.stl` | **Print first** (about 5 minutes). A 1 mm outline of the plate, the screen's outline and its 4 screw holes. It should drop into the tin about 5 mm from the walls, and when you lay the screen on it, the holes in its corner ears should sit over the 4 small rings. |
| `deck_inlay_one_print.stl` | **Everything else in one go**, already laid out on the 180 × 180 mm bed: the plate with its 4 legs (it prints upside down, screen side on the bed, legs pointing up) and the Pi tray beside it. Don't rotate or re-arrange it. If your slicer offers to split it into objects, either answer is fine. |

Turn off skirt and brim (the parts come within 2 mm of the bed edge). 0.2 mm layers, 2 walls, 15% infill.

The tin sizes were measured from photos, so they're estimates. If the fit test is off, measure the tin and change `TIN_*`, `PLATE` and `PLATE_TOP` at the top of `tin_inlay.py`.

## Extra hardware per deck

4 × M2.5 × 10 mm screws and 4 × M2.5 nuts (the screen's ear holes are about 2.7 mm, too small for M3), a short USB-A to micro-USB cable (Pi → screen power and touch), and a rubber grommet for the power cable hole.

## Assembly

1. Push the Pi's four corner holes onto the tray's pins and set the tray in the middle of the tin's floor. The plastic keeps the Pi off the metal.
2. Plug in the keyboard receiver, the flat HDMI cable and the micro-USB cable.
3. Push an M2.5 nut into each of the four hex pockets on the round bosses under the plate. They're a snug fit, so press them in with a fingertip or the flat of a screwdriver. The screws only ever thread into these metal nuts, never into the plastic, so you can take the screen off and put it back as often as you like without wearing the inlay.
4. Stand the plate in the tin over the Pi, feed the HDMI and USB cables up through the slot, and plug them into the screen's side.
5. Lay the screen on the plate with its ports towards the slot, and screw it down through its 4 corner ears into the nuts. Snug is enough: don't force them.
6. **Power cable:** the tin needs a hole. File a small notch in the base's rim, or drill a 10 mm hole in the side with a step drill, and fit a rubber grommet so the cable can't rub on the metal edge.
7. Lift the plate out by the finger hole whenever you need to reach the Pi.

The metal tin weakens Wi-Fi when it's closed. With the lid open it should be fine; if not, use the USB Wi-Fi dongle on a short extension near the opening.

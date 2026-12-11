# Tin deck inlay (5" HDMI Display-B + Raspberry Pi 3 Model B)

Turns the green metal lunch tin into the deck's case. The screen sits on a plate near the top of the tin; the Pi sits on a tray on the tin's floor, underneath it.

## Print (Bambu Lab A1 mini, PLA, no supports)

| File | Print | Notes |
|---|---|---|
| `fit_test.stl` | 1 | **Print this first** (about 5 minutes): a 1 mm outline of the plate. It should drop into the tin about 5 mm from the walls at the plate's height. |
| `deck_plate.stl` | 1 | 172 × 120 × 4 mm, top face up |
| `leg.stl` | 4 | 56 mm tall, standing up |
| `pi_tray.stl` | 1 | pegs up |

The tin sizes were measured from photos, so they're estimates. If the fit-test ring is too big, too small or sits at the wrong height, measure the tin and change the `TIN_*`, `PLATE` and `PLATE_TOP` numbers at the top of `tin_inlay.py`.

## Assembly

1. Push the Pi's four corner holes onto the tray's pins and stand the tray in the middle of the tin's floor. The plastic keeps the Pi off the metal.
2. Plug in the keyboard receiver, the flat HDMI cable and a short micro-USB cable (Pi USB port → screen's touch/power port).
3. Push the four legs' pegs into the holes under the plate and stand it in the tin, over the Pi.
4. Feed the HDMI and USB cables up through the slot, plug them into the screen's side, and lay the screen in its pocket with its ports towards the slot. A few small pieces of double-sided foam tape under the screen's corner ears hold it.
5. **Power cable:** the tin needs a hole. File a small notch in the base's rim, or drill a 10 mm hole in the side with a step drill, and fit a rubber grommet so the cable can't rub on the metal edge.
6. Lift the plate out by the finger hole whenever you need to reach the Pi.

The metal tin weakens Wi-Fi when it's closed. With the lid open it should be fine; if not, use the USB Wi-Fi dongle on a short extension near the opening.

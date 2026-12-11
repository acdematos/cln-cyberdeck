# Tin deck inlay (5" HDMI Display-B + Raspberry Pi 3 Model B)

Turns the green metal lunch tin into the deck's case. The Pi is fixed to the back of the screen, so they go in as one unit: the screen screws onto a plate near the top of the tin, which stands on four legs, and the Pi hangs down through the opening underneath.

## Print: 2 jobs on the Bambu Lab A1 mini (PLA, no supports)

| File | What it is |
|---|---|
| `fit_test.stl` | **Print first** (about 5 minutes). A 1 mm outline of the plate, the screen's outline and its 4 screw holes. It should drop into the tin about 5 mm from the walls, and when you lay the screen on it, the holes in its corner ears should sit over the 4 small rings. |
| `deck_inlay_one_print.stl` | **The inlay in one piece**: the plate with its 4 legs. It prints upside down (screen side on the bed, legs pointing up), so it needs no supports. Don't rotate it. |

The plate is 172 mm wide, so turn off skirt and brim. 0.2 mm layers, 2 walls, 15% infill.

The tin sizes were measured from photos, so they're estimates. If the fit test is off, measure the tin and change `TIN_*`, `PLATE` and `PLATE_TOP` at the top of `tin_inlay.py`.

## Extra hardware per deck

4 × M2.5 × 10 mm screws and 4 × M2.5 nuts (the screen's ear holes are about 2.7 mm, too small for M3), a short USB-A to micro-USB cable (Pi → screen power and touch), and a rubber grommet for the power cable hole. Fix the Pi to the screen's back with the standoffs that came with the screen.

## Assembly

1. Fix the Pi to the back of the screen, and plug in the keyboard receiver, the HDMI cable and the micro-USB cable between them.
2. Stand the plate in the tin. The legs keep the Pi well above the tin's metal floor.
3. Push an M2.5 nut into each of the four hex pockets on the round bosses under the plate. They're a snug fit, so press them in with a fingertip or the flat of a screwdriver. The screws only ever thread into these metal nuts, never into the plastic, so you can take the screen off and put it back as often as you like without wearing the inlay.
4. Lower the screen, with the Pi on its back, onto the plate: the Pi goes down through the opening, and the cables from the screen's right-side plugs curl down through the wider part of the opening on the right.
5. Screw the screen down through its 4 corner ears into the nuts. Snug is enough: don't force them.
6. **Power cable:** the tin needs a hole. File a small notch in the base's rim, or drill a 10 mm hole in the side with a step drill, and fit a rubber grommet so the cable can't rub on the metal edge.
7. To reach the Pi, unscrew the screen and lift it out with the Pi, or lift the whole plate out by the finger hole.

The metal tin weakens Wi-Fi when it's closed. With the lid open it should be fine; if not, use the USB Wi-Fi dongle on a short extension near the opening.

# DECK: software for the CLN team cyberdecks

A terminal app for the Raspberry Pi 2 decks (Raspberry Pi OS Lite, no desktop needed). One menu:

| # | Screen | What it does |
|---|---|---|
| 1 | **Chat** | Encrypted team chat. Works on the same Wi-Fi with no setup, and from home through a VPN (see below). |
| 2 | **HELP!** | The help button. Sends an alert that pops up on every deck, whatever screen it's on. Press `h` from the menu. |
| 3 | **Library** | Reads `.epub` and `.txt` e-books and remembers your page in each one. Press `u` to upload books from a phone or laptop. |
| 4 | **Arcade** | BRICKFALL, an Atari-style brick-breaker with a saved high score. |
| 5 | **Screensaver** | The CLN logo as a 3D slab, twirling. Starts by itself after 2 minutes idle. |
| 6 | **Background** | Switch between a black and a white background (or press `t` in the menu). Each deck remembers its own choice. |

## Install (on each deck)

1. Copy this `deck` folder to the Pi (USB stick, or `scp -r deck pi@deck-01.local:`).
2. On the Pi, with internet access:
   ```
   cd deck
   sh install.sh
   ```
   This installs the app plus `python3-cryptography` (encryption) and `python3-pil` (logo images).
3. To boot straight into the menu: `sudo raspi-config` → System Options → Boot / Auto Login → **Console Autologin**. Reboot.
4. On first start, type the **team passphrase**. Use exactly the same one on all 5 decks (8+ characters). Check that the 4-character key code shown in the menu (for example `key #7f3a`) matches on every deck.

Type `deck` to open the menu any time; **Exit** goes back to the Linux prompt.

## Chat and the help button

- **Encryption:** every message, help alert and "who's online" ping is encrypted with AES-256-GCM using a key made from the team passphrase. Without it, others on the same network can't read or fake messages. A deck with the wrong passphrase shows a red warning line in the chat instead of its messages.
- **The passphrase is the only protection.** Anyone who knows it can read everything, so share it in person and change it (`/key` in the chat, on every deck) if someone leaves the team. The derived key is stored in `~/.deck/settings.json`, readable only by the deck's user.
- **Asking for help:** press `h` in the menu (or type `/sos what you need` in the chat). Every deck beeps and shows a red **HELP NEEDED** box. Pressing `y` there answers "I'm coming", which pops up a green box on the deck that asked.
- **Chat commands:** `/nick NAME` · `/who` · `/sos TEXT` · `/peers NAMES` · `/key` · `/help` · Esc to leave.

## Working from home

On the same Wi-Fi the decks find each other on their own. At home each deck is on a different network, so they need a private VPN between them. The simplest is **Tailscale**:

1. On each deck: install Tailscale (see tailscale.com/download/linux/rpi) and run `sudo tailscale up`, signing in to the same team account. Note that Tailscale's free Personal plan is for non-commercial use; company use needs a paid plan.
2. In the chat on each deck, list the other decks once:
   ```
   /peers deck-01 deck-02 deck-03 deck-04 deck-05
   ```
   (Tailscale names or their `100.x.y.z` addresses both work.)

From then on, every message and help alert goes both to the local Wi-Fi and directly to each listed deck. It's still encrypted with the team passphrase on top of the VPN's own encryption. `/peers none` turns it off.

## Logo

The CLN logo is built in (`logo.png`, with `logo.txt` as a fallback). To use a different logo on one deck, put it at `~/.deck/logo.png` (transparent background works best) and preview it as text:

```
python3 /opt/deck/twirl.py --check
```

## Books

To upload books, open **Library** and press **`u`**. The deck shows a web address (like `http://192.168.0.23:8080`) and a 4-digit code. On a phone or laptop on the same Wi-Fi (or the VPN), open that address, type the code, pick `.epub` or `.txt` files and tap **Send to deck**. The books appear in the Library straight away, and the upload page closes when you leave that screen.

- The code changes every time you open the upload screen, and 10 wrong tries close the page.
- The upload page isn't encrypted (plain HTTP). Use it on a network you trust.
- You can also copy files straight into `~/Books` (USB stick or `scp`).
- Free public-domain books: gutenberg.org. DRM-protected store e-books won't open.

## Controls

| Where | Keys |
|---|---|
| Menu | Up/Down or 1–7, Enter · `h` = HELP! · `t` = black/white background |
| Chat | type, Enter to send · Esc to leave |
| Help alert | `y` = I'm coming · any other key closes it |
| Library | Up/Down, Enter · `u` upload books · in a book: Space/PgDn next page, b/PgUp back, Up/Down one line, q back |
| Arcade | Left/Right or A/D move · Space launch · p pause · q quit |
| Screensaver | any key |

## The 5" screen (800×480)

- Set the resolution as described in the build guide (`video=HDMI-A-1:800x480@60` in `/boot/firmware/cmdline.txt`).
- Font: `sudo dpkg-reconfigure console-setup` → UTF-8 → Latin → **Terminus** → **10x20**. That gives 80×24 characters, the size this app was designed and tested for.
- The touch layer is optional: everything works from the keyboard.

## Settings

- **Screensaver delay:** set `DECK_IDLE` in seconds (0 = off), e.g. add `export DECK_IDLE=300` to `~/.profile`.
- **Chat port:** UDP 50505 (`DECK_CHAT_PORT` to change; must match on all decks).
- **Upload page port:** TCP 8080 (`DECK_UPLOAD_PORT` to change).
- **Saved data** lives in `~/.deck/`: name, team key, peers, background, bookmarks, high score, chat history.

## 3D-printed case

The `case/` folder has a scallop-shell clamshell case for the Bambu Lab A1 mini (see `case/README.md`).

## Files

`deck.py` menu · `net.py` encrypted network + help alerts · `upload.py` book upload page · `chat.py` · `reader.py` · `arcade.py` · `twirl.py` screensaver · `common.py` shared helpers · `logo.png`/`logo.txt` CLN logo · `install.sh`

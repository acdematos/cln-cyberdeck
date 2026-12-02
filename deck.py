#!/usr/bin/env python3
"""DECK: the team cyberdeck menu. Run with `deck` after installing."""
import curses
import locale
import os
import sys

os.environ.setdefault("ESCDELAY", "25")  # make the Esc key respond fast
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

import arcade  # noqa: E402
import chat  # noqa: E402
import common  # noqa: E402
import net  # noqa: E402
import overdue  # noqa: E402
import reader  # noqa: E402
import twirl  # noqa: E402

MENU = [
    ("Chat", "encrypted team chat", chat.run),
    ("HELP!", "ask the team for help", net.ask_for_help),
    ("Library", "read e-books", reader.run),
    ("Arcade", "BRICKFALL", arcade.run),
    ("Quest", "OVERDUE! Library of Things", overdue.run),
    ("Screensaver", "show the logo now", twirl.run),
    ("Background", "", "theme"),
    ("Exit", "back to the Linux prompt", None),
]

BANNER = [
    "+-------------------------+",
    "|   C Y B E R  D E C K    |",
    "+-------------------------+",
]


def draw(stdscr, sel):
    stdscr.erase()
    h, w = stdscr.getmaxyx()
    hub = net.HUB
    gap = 2 if h >= len(BANNER) + len(MENU) * 2 + 4 else 1
    top = max(0, (h - (len(BANNER) + len(MENU) * gap + 4)) // 2)
    for i, line in enumerate(BANNER):
        common.center(stdscr, top + i, line, common.color(common.CYAN) | curses.A_BOLD)
    if hub.running:
        status = f"{hub.nick}  ·  {len(hub.online())} other deck(s) online  ·  key #{hub.code()}"
        common.center(stdscr, top + len(BANNER), status, common.color(common.GREEN))
    else:
        common.center(stdscr, top + len(BANNER), hub.error or "chat offline", common.color(common.YELLOW))
    y = top + len(BANNER) + 2
    x = max(0, (w - 44) // 2)
    for i, (name, desc, _) in enumerate(MENU):
        if name == "Chat" and hub.unread:
            desc = f"{hub.unread} new message(s)"
        if name == "Background":
            desc = f"{common.theme()} (Enter to switch)"
        label = f" {i + 1}  {name:<12}"
        attr = curses.A_REVERSE | curses.A_BOLD if i == sel else curses.A_BOLD
        if name == "HELP!":
            attr |= common.color(common.RED)
        common.put(stdscr, y, x, label, attr)
        dattr = common.color(common.CYAN) | curses.A_BOLD if name == "Chat" and hub.unread else 0
        common.put(stdscr, y, x + len(label) + 1, desc, dattr)
        y += gap
    common.center(stdscr, h - 1, f"Up/Down or 1-{len(MENU)}, Enter   ·   h = HELP!   ·   t = background", curses.A_DIM)
    stdscr.refresh()


def main(stdscr):
    curses.curs_set(0)
    common.init_colors(stdscr)
    stdscr.keypad(True)
    hub = net.HUB
    if not common.load_json("settings.json", {}).get("nick"):
        net.ask_name(stdscr)            # first run: whose deck is this?
    if not hub.has_key():
        net.change_passphrase(stdscr)   # first run: Esc skips, chat asks again later
    hub.start()
    idle = common.Idle()
    sel = 0
    try:
        while True:
            stdscr.timeout(500)
            net.check_alert(stdscr, 500)
            draw(stdscr, sel)
            key = stdscr.getch()
            if key == -1:
                if idle.due():
                    twirl.run(stdscr)
                    idle.touch()
                continue
            idle.touch()
            if key in (curses.KEY_UP, ord("k")):
                sel = (sel - 1) % len(MENU)
            elif key in (curses.KEY_DOWN, ord("j")):
                sel = (sel + 1) % len(MENU)
            elif key in (ord("h"), ord("H"), curses.KEY_F1):
                sel, key = 1, 10
            elif key in (ord("t"), ord("T")):
                common.set_theme("white" if common.theme() == "black" else "black", stdscr)
                continue
            elif ord("1") <= key < ord("1") + len(MENU):
                sel, key = key - ord("1"), 10
            if key in (10, 13, curses.KEY_ENTER):
                func = MENU[sel][2]
                if func is None:
                    return
                if func == "theme":
                    common.set_theme("white" if common.theme() == "black" else "black", stdscr)
                    continue
                func(stdscr)
                curses.curs_set(0)
                idle.touch()
    finally:
        hub.stop()


if __name__ == "__main__":
    locale.setlocale(locale.LC_ALL, "")
    curses.wrapper(main)

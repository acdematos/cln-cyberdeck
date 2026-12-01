"""Shared helpers for the deck app: colors, safe drawing, settings, idle timer."""
import curses
import json
import os
import textwrap
import time

HERE = os.path.dirname(os.path.realpath(__file__))
DATA = os.path.expanduser(os.environ.get("DECK_DATA", "~/.deck"))
os.makedirs(DATA, exist_ok=True)

# Seconds without a key press before the screensaver starts (0 = never).
IDLE_SECONDS = int(os.environ.get("DECK_IDLE", "120"))

GREEN, CYAN, YELLOW, MAGENTA, RED, BLUE, WHITE, BASE = range(1, 9)
THEMES = ("black", "white")   # background colour


def theme():
    t = load_json("settings.json", {}).get("theme", "black")
    return t if t in THEMES else "black"


def set_theme(name, stdscr=None):
    settings = load_json("settings.json", {})
    settings["theme"] = name
    save_json("settings.json", settings)
    init_colors(stdscr)


def init_colors(stdscr=None):
    """Set up colour pairs for the chosen background, black or white."""
    if not curses.has_colors():
        return
    curses.start_color()
    c = curses
    if theme() == "white":
        bg, base_fg = c.COLOR_WHITE, c.COLOR_BLACK
        # darker inks that stay readable on a white background
        inks = (c.COLOR_GREEN, c.COLOR_BLUE, c.COLOR_MAGENTA, c.COLOR_MAGENTA,
                c.COLOR_RED, c.COLOR_BLUE, c.COLOR_BLACK)
    else:
        try:
            c.use_default_colors()
            bg, base_fg = -1, -1
        except c.error:
            bg, base_fg = c.COLOR_BLACK, c.COLOR_WHITE
        inks = (c.COLOR_GREEN, c.COLOR_CYAN, c.COLOR_YELLOW, c.COLOR_MAGENTA,
                c.COLOR_RED, c.COLOR_BLUE, c.COLOR_WHITE)
    for pair, fg in zip((GREEN, CYAN, YELLOW, MAGENTA, RED, BLUE, WHITE), inks):
        c.init_pair(pair, fg, bg)
    c.init_pair(BASE, base_fg, bg)
    if os.environ.get("TERM") == "linux":
        # The Pi's console draws "white" as light grey; make it real white
        # for the white theme and put the normal grey back for black.
        import sys
        sys.stdout.write("\033]P7ffffff" if theme() == "white" else "\033]P7aaaaaa")
        sys.stdout.flush()
    if stdscr is not None:
        stdscr.bkgd(" ", c.color_pair(BASE))   # paints the whole screen
        stdscr.clear()


def color(pair):
    return curses.color_pair(pair) if curses.has_colors() else 0


def put(win, y, x, text, attr=0):
    """addstr that never crashes on edges or tiny screens."""
    h, w = win.getmaxyx()
    if y < 0 or y >= h or x >= w:
        return
    if x < 0:
        text, x = text[-x:], 0
    room = w - x - (1 if y == h - 1 else 0)  # last cell of last row raises
    if room <= 0:
        return
    try:
        win.addstr(y, x, text[:room], attr)
    except curses.error:
        pass


def center(win, y, text, attr=0):
    w = win.getmaxyx()[1]
    put(win, y, max(0, (w - len(text)) // 2), text, attr)


def load_json(name, default):
    try:
        with open(os.path.join(DATA, name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(name, data):
    path = os.path.join(DATA, name)
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # private: holds the team key
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def prompt(stdscr, title, question, secret=False, max_len=200):
    """Ask for one line of text. Returns the text, or None if Esc was pressed."""
    buf = ""
    curses.curs_set(1)
    stdscr.timeout(-1)
    try:
        while True:
            stdscr.erase()
            h, w = stdscr.getmaxyx()
            put(stdscr, 0, 0, f" {title}".ljust(w - 1), curses.A_REVERSE | curses.A_BOLD)
            lines = textwrap.wrap(question, max(10, w - 4))
            for i, line in enumerate(lines):
                put(stdscr, 2 + i, 2, line)
            y = 3 + len(lines)
            shown = ("*" * len(buf)) if secret else buf
            shown = shown[-(w - 6):]
            put(stdscr, y, 2, "> " + shown, curses.A_BOLD)
            put(stdscr, h - 1, 0, " Enter OK   Esc cancel", curses.A_DIM)
            try:
                stdscr.move(y, min(w - 2, 4 + len(shown)))
            except curses.error:
                pass
            stdscr.refresh()
            ch = stdscr.get_wch()
            if ch in ("\n", "\r", curses.KEY_ENTER):
                return buf.strip()
            if ch == "\x1b":
                return None
            if ch in (curses.KEY_BACKSPACE, "\x7f", "\b"):
                buf = buf[:-1]
            elif isinstance(ch, str) and ch.isprintable() and len(buf) < max_len:
                buf += ch
    finally:
        curses.curs_set(0)


def notice(stdscr, text, pair=WHITE, wait=True):
    """Show a short message in the middle of the screen."""
    h, w = stdscr.getmaxyx()
    stdscr.erase()
    center(stdscr, h // 2, f" {text} "[: w - 1], color(pair) | curses.A_BOLD | curses.A_REVERSE)
    if wait:
        center(stdscr, h // 2 + 2, "press any key", curses.A_DIM)
    stdscr.refresh()
    if wait:
        stdscr.timeout(-1)
        stdscr.getch()


class Idle:
    """Tracks the time since the last key press."""

    def __init__(self):
        self.last = time.monotonic()

    def touch(self):
        self.last = time.monotonic()

    def due(self):
        return IDLE_SECONDS > 0 and time.monotonic() - self.last > IDLE_SECONDS

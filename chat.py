"""Chat screen. The network side (encryption, help alerts) lives in net.py."""
import curses
import textwrap
import time

import common
import net
import twirl

HELP = ("/sos TEXT ask for help   /nick NAME   /who   /peers NAMES (remote decks)   "
        "/key new passphrase   Esc leave")


def draw(stdscr, hub, buf):
    stdscr.erase()
    h, w = stdscr.getmaxyx()
    online = hub.online()
    head = f" CHAT  {hub.nick}  key #{hub.code()}  online: {', '.join(online) or 'nobody yet'}"
    common.put(stdscr, 0, 0, head.ljust(w - 1), curses.A_REVERSE | curses.A_BOLD)
    with hub.lock:
        lines = list(hub.lines)
        bad = hub.bad_packets
    rows = []
    for pair, text, dim in lines:
        for part in textwrap.wrap(text, max(10, w - 1)) or [""]:
            rows.append((pair, part, dim))
    room = h - 3
    for i, (pair, part, dim) in enumerate(rows[-room:]):
        common.put(stdscr, 1 + i, 0, part, common.color(pair) | (curses.A_DIM if dim else 0))
    rule = "-" * (w - 1)
    if bad:
        rule = f"-- {bad} message(s) from a deck with a different passphrase "[: w - 1].ljust(w - 1, "-")
    common.put(stdscr, h - 2, 0, rule, common.color(common.RED) if bad else curses.A_DIM)
    shown = buf[-(w - 3):]
    common.put(stdscr, h - 1, 0, "> " + shown, curses.A_BOLD)
    try:
        stdscr.move(h - 1, min(w - 2, 2 + len(shown)))
    except curses.error:
        pass
    stdscr.refresh()


def run(stdscr):
    hub = net.HUB
    if not net.ensure_started(stdscr):
        return
    if not any("Esc leave" in t for _, t, _ in hub.lines):
        hub.add(common.YELLOW, HELP)
    buf = ""
    idle = common.Idle()
    seen = hub.count
    curses.curs_set(1)
    stdscr.timeout(100)

    while True:
        with hub.lock:
            hub.unread = 0
            fresh = hub.count != seen
            seen = hub.count
        if fresh:
            curses.beep()
        if net.check_alert(stdscr, 100):
            curses.curs_set(1)
        draw(stdscr, hub, buf)
        try:
            ch = stdscr.get_wch()
        except curses.error:
            ch = None
        if ch is None:
            if idle.due():
                twirl.run(stdscr)
                idle.touch()
                curses.curs_set(1)
                stdscr.timeout(100)
            continue
        idle.touch()

        if ch in ("\n", "\r", curses.KEY_ENTER):
            text, buf = buf.strip(), ""
            if not text:
                continue
            stamp = time.strftime("%H:%M")
            if text in ("/quit", "/q"):
                break
            if text in ("/help", "/?"):
                hub.add(common.YELLOW, HELP)
            elif text == "/who":
                hub.add(common.YELLOW, "* online: " + (", ".join(hub.online()) or "nobody"))
            elif text.startswith("/nick "):
                new = text[6:].strip()[:20]
                if new:
                    hub.set_nick(new)
                    hub.add(common.YELLOW, f"* you are now {new}")
            elif text == "/sos" or text.startswith("/sos "):
                err = hub.send("sos", text[5:].strip())
                hub.add(common.RED, err or f"[{stamp}] !! you asked for help: {text[5:].strip() or '(no details)'}")
            elif text == "/peers":
                hub.add(common.YELLOW, "* remote decks: " + (" ".join(hub.get_peers()) or
                        "none (same Wi-Fi only). Example: /peers deck-01 deck-02 100.101.1.5"))
            elif text.startswith("/peers "):
                names = text[7:].split()
                if names == ["none"]:
                    names = []
                hub.set_peers(names)
                hub.add(common.YELLOW, "* remote decks set: " + (" ".join(names) or "none"))
            elif text == "/key":
                if net.change_passphrase(stdscr):
                    curses.curs_set(1)
                stdscr.timeout(100)
            elif text.startswith("/"):
                hub.add(common.RED, "unknown command. " + HELP)
            else:
                err = hub.send("msg", text)
                hub.add(common.GREEN, f"[{stamp}] {hub.nick}: {text[:net.MAX_LEN]}")
                net.log_line(hub.nick, text[:net.MAX_LEN])
                if err:
                    hub.add(common.RED, err)
            with hub.lock:
                seen = hub.count   # don't beep for our own lines
        elif ch == "\x1b":
            break
        elif ch in (curses.KEY_BACKSPACE, "\x7f", "\b"):
            buf = buf[:-1]
        elif isinstance(ch, str) and ch.isprintable() and len(buf) < net.MAX_LEN:
            buf += ch
    curses.curs_set(0)

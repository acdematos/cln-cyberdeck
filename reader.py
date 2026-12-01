"""E-book reader for .epub and .txt files in ~/Books. Remembers your page."""
import curses
import os
import posixpath
import re
import textwrap
import xml.etree.ElementTree as ET
import zipfile
from html.parser import HTMLParser
from urllib.parse import unquote

import common
import net
import twirl
import upload

BOOKS = os.path.expanduser(os.environ.get("DECK_BOOKS", "~/Books"))
BLOCK = {"p", "div", "br", "hr", "li", "tr", "blockquote", "section", "pre",
         "h1", "h2", "h3", "h4", "h5", "h6", "dt", "dd", "figcaption"}
SKIP = {"script", "style", "head", "title"}


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in SKIP:
            self.skip += 1
        elif tag in BLOCK:
            self.parts.append("\n")

    def handle_startendtag(self, tag, attrs):
        if tag in BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)

    def paragraphs(self):
        text = "".join(self.parts)
        return [" ".join(line.split()) for line in text.split("\n") if line.strip()]


def load_epub(path):
    with zipfile.ZipFile(path) as z:
        container = ET.fromstring(z.read("META-INF/container.xml"))
        rootfile = container.find(".//{*}rootfile").get("full-path")
        opf = ET.fromstring(z.read(rootfile))
        base = posixpath.dirname(rootfile)
        title_el = opf.find(".//{*}title")
        title = (title_el.text or "").strip() if title_el is not None else ""
        manifest = {item.get("id"): item.get("href") for item in opf.findall(".//{*}item")}
        paras = []
        for ref in opf.findall(".//{*}itemref"):
            href = manifest.get(ref.get("idref"))
            if not href:
                continue
            name = posixpath.normpath(posixpath.join(base, unquote(href.split("#")[0])))
            try:
                html = z.read(name).decode("utf-8", "replace")
            except KeyError:
                continue
            parser = _Text()
            parser.feed(html)
            parser.close()
            paras.extend(parser.paragraphs())
    return title or os.path.basename(path), paras


def load_txt(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    text = text.replace("\r\n", "\n")
    paras = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text)]
    return os.path.basename(path), [p for p in paras if p]


def load_book(path):
    if path.lower().endswith(".epub"):
        return load_epub(path)
    return load_txt(path)


def paginate(paras, width):
    rows = []
    for i, para in enumerate(paras):
        for line in textwrap.wrap(para, width) or [""]:
            rows.append((i, line))
        rows.append((i, ""))
    return rows or [(0, "(this book is empty)")]


def list_books():
    os.makedirs(BOOKS, exist_ok=True)
    return sorted(f for f in os.listdir(BOOKS) if f.lower().endswith((".epub", ".txt")))


def message(stdscr, lines):
    stdscr.erase()
    for i, line in enumerate(lines):
        common.put(stdscr, 1 + i, 2, line)
    stdscr.refresh()
    stdscr.timeout(-1)
    stdscr.getch()


def read(stdscr, filename):
    path = os.path.join(BOOKS, filename)
    stdscr.erase()
    common.put(stdscr, 1, 2, "Opening " + filename + " ...")
    stdscr.refresh()
    try:
        title, paras = load_book(path)
    except Exception as e:  # a broken file should never crash the deck
        message(stdscr, [f"Could not open {filename}:", str(e), "", "Press any key."])
        return

    marks = common.load_json("bookmarks.json", {})
    para_at = int(marks.get(filename, 0))
    width = rows = None
    top = 0
    idle = common.Idle()
    stdscr.timeout(1000)

    while True:
        h, w = stdscr.getmaxyx()
        text_w = max(20, min(w - 4, 76))
        if text_w != width:  # first open or screen resized: re-wrap, keep place
            width = text_w
            rows = paginate(paras, width)
            top = next((i for i, (p, _) in enumerate(rows) if p >= para_at), 0)
        page = max(1, h - 2)
        top = max(0, min(top, len(rows) - 1))
        para_at = rows[top][0]

        stdscr.erase()
        left = max(0, (w - width) // 2)
        common.put(stdscr, 0, 0, f" {title}"[: w - 1].ljust(w - 1), curses.A_REVERSE)
        for i, (_, line) in enumerate(rows[top: top + page]):
            common.put(stdscr, 1 + i, left, line)
        pct = int(100 * min(len(rows), top + page) / len(rows))
        common.put(stdscr, h - 1, 0,
                   f" {pct}%   Space/PgDn next  b/PgUp back  Up/Down line  q back",
                   curses.A_DIM)
        stdscr.refresh()

        key = stdscr.getch()
        if key == -1:
            if idle.due():
                twirl.run(stdscr)
                idle.touch()
                stdscr.timeout(1000)
            net.check_alert(stdscr, 1000)
            continue
        idle.touch()
        if key in (ord(" "), curses.KEY_NPAGE, curses.KEY_RIGHT, ord("n")):
            if top + page < len(rows):
                top += page
        elif key in (ord("b"), curses.KEY_PPAGE, curses.KEY_LEFT, ord("p")):
            top -= page
        elif key in (curses.KEY_DOWN, ord("j")):
            top += 1
        elif key in (curses.KEY_UP, ord("k")):
            top -= 1
        elif key == curses.KEY_HOME:
            top = 0
        elif key == curses.KEY_END:
            top = max(0, len(rows) - page)
        elif key in (ord("q"), 27):
            break
        top = max(0, min(top, len(rows) - 1))
        para_at = rows[top][0]
        marks[filename] = para_at
        common.save_json("bookmarks.json", marks)


def run(stdscr):
    curses.curs_set(0)
    sel = 0
    idle = common.Idle()
    while True:
        books = list_books()
        h, w = stdscr.getmaxyx()
        stdscr.erase()
        common.put(stdscr, 0, 0, " LIBRARY".ljust(w - 1), curses.A_REVERSE | curses.A_BOLD)
        if not books:
            common.put(stdscr, 2, 2, "No books yet. Press u to send some from your phone or laptop.")
            common.put(stdscr, 3, 2, "Free classics: gutenberg.org")
        sel = max(0, min(sel, len(books) - 1))
        room = h - 3
        start = max(0, sel - room + 1)
        for i, name in enumerate(books[start: start + room]):
            idx = start + i
            attr = curses.A_REVERSE if idx == sel else 0
            common.put(stdscr, 2 + i, 2, f" {name} ", attr)
        common.put(stdscr, h - 1, 0, " Up/Down choose  Enter read  u upload books  q back", curses.A_DIM)
        stdscr.refresh()
        stdscr.timeout(1000)
        key = stdscr.getch()
        if key == -1:
            if idle.due():
                twirl.run(stdscr)
                idle.touch()
            net.check_alert(stdscr, 1000)
            continue
        idle.touch()
        if key in (curses.KEY_UP, ord("k")):
            sel -= 1
        elif key in (curses.KEY_DOWN, ord("j")):
            sel += 1
        elif key in (10, 13, curses.KEY_ENTER) and books:
            read(stdscr, books[sel])
        elif key in (ord("u"), ord("U")):
            upload.run(stdscr, BOOKS)
        elif key in (ord("q"), 27):
            return

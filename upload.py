"""Receive e-books from a phone or laptop through a small web page.

While this screen is open the deck serves an upload page. Open the address
shown on screen in any browser on the same Wi-Fi (or the VPN), type the
4-digit code, pick .epub or .txt files and send. The page stops when you
leave the screen.
"""
import curses
import html
import os
import re
import secrets
import socket
import subprocess
import threading
import time
import zipfile
from email.parser import BytesParser
from email.policy import default as email_policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import common

PORT = int(os.environ.get("DECK_UPLOAD_PORT", "8080"))
MAX_BYTES = 60 * 1024 * 1024
ALLOWED = (".epub", ".txt")

PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Send books to {deck}</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:32rem;margin:2rem auto;padding:0 1rem;line-height:1.5}}
input,button{{font-size:1.1rem;padding:.5rem;margin:.3rem 0;width:100%;box-sizing:border-box}}
button{{background:#111;color:#fff;border:0;border-radius:.4rem}}
.msg{{padding:.6rem;border-radius:.4rem;background:#eef}}
</style></head><body>
<h1>Send books to {deck}</h1>
{message}
<form method="post" action="/" enctype="multipart/form-data">
<label>Code shown on the deck<input name="code" inputmode="numeric" autocomplete="off" required></label>
<label>E-books (.epub or .txt)<input type="file" name="books" accept=".epub,.txt" multiple required></label>
<button type="submit">Send to deck</button>
</form>
<p>DRM-protected store e-books will not open on the deck. Free books: gutenberg.org</p>
</body></html>"""


def safe_name(name):
    name = os.path.basename(name.replace("\\", "/"))
    name = re.sub(r"[^\w.\- ()]", "_", name).strip(" .") or "book"
    return name[:120]


def valid_book(name, data):
    if name.lower().endswith(".epub"):
        try:
            with zipfile.ZipFile(__import__("io").BytesIO(data)) as z:
                return "META-INF/container.xml" in z.namelist()
        except zipfile.BadZipFile:
            return False
    return True


def store(books_dir, name, data):
    base, ext = os.path.splitext(safe_name(name))
    path = os.path.join(books_dir, base + ext)
    n = 2
    while os.path.exists(path):
        path = os.path.join(books_dir, f"{base} ({n}){ext}")
        n += 1
    with open(path, "wb") as f:
        f.write(data)
    return os.path.basename(path)


class Receiver:
    def __init__(self, books_dir, deck_name):
        self.books_dir = books_dir
        self.deck = deck_name
        self.code = f"{secrets.randbelow(10000):04d}"
        self.received = []     # file names
        self.failures = 0
        self.lock = threading.Lock()
        self.server = None

    def handle_post(self, ctype, body):
        """Returns a message for the web page."""
        if self.failures >= 10:
            return "Too many wrong codes. Close and reopen the upload screen on the deck."
        msg = BytesParser(policy=email_policy).parsebytes(
            b"Content-Type: " + ctype.encode("latin-1") + b"\r\n\r\n" + body)
        if not msg.is_multipart():
            return "Nothing received."
        code, files = "", []
        for part in msg.iter_parts():
            field = part.get_param("name", header="content-disposition")
            if field == "code":
                code = (part.get_content() or "").strip()
            elif field == "books" and part.get_filename():
                files.append((part.get_filename(), part.get_payload(decode=True) or b""))
        if not secrets.compare_digest(code, self.code):
            with self.lock:
                self.failures += 1
            return "Wrong code. Check the 4 digits on the deck's screen."
        saved, skipped = [], []
        for name, data in files:
            if not name.lower().endswith(ALLOWED) or not data or not valid_book(name, data):
                skipped.append(name)
                continue
            saved.append(store(self.books_dir, name, data))
        with self.lock:
            self.received.extend(saved)
        parts = []
        if saved:
            parts.append("Sent: " + ", ".join(saved))
        if skipped:
            parts.append("Skipped (not a readable .epub or .txt): " + ", ".join(skipped))
        return " · ".join(parts) or "No files selected."

    def start(self):
        receiver = self

        class Handler(BaseHTTPRequestHandler):
            def _page(self, message="", status=200):
                body = PAGE.format(deck=html.escape(receiver.deck),
                                   message=f'<p class="msg">{html.escape(message)}</p>' if message else "")
                data = body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                self._page()

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                if length <= 0 or length > MAX_BYTES:
                    self._page("Files too large: send up to 60 MB at a time.", 413)
                    return
                body = self.rfile.read(length)
                try:
                    message = receiver.handle_post(self.headers.get("Content-Type", ""), body)
                except Exception:
                    message = "Something went wrong reading the upload. Try again."
                self._page(message)

            def log_message(self, *args):
                pass   # keep the deck's screen clean

        self.server = ThreadingHTTPServer(("", PORT), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()


def addresses():
    """Addresses people can type in a browser: Wi-Fi IP, VPN IP, hostname."""
    ips = []
    try:
        out = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=2).stdout
        ips = [ip for ip in out.split() if ":" not in ip]
    except (OSError, subprocess.SubprocessError):
        pass
    host = socket.gethostname()
    urls = [f"http://{ip}:{PORT}" for ip in ips]
    urls.append(f"http://{host}.local:{PORT}")
    return urls


def run(stdscr, books_dir):
    os.makedirs(books_dir, exist_ok=True)
    receiver = Receiver(books_dir, socket.gethostname())
    try:
        receiver.start()
    except OSError as e:
        common.notice(stdscr, f"Could not start the upload page: {e}", common.RED)
        return
    urls = addresses()
    curses.curs_set(0)
    stdscr.timeout(500)
    try:
        while True:
            stdscr.erase()
            h, w = stdscr.getmaxyx()
            common.put(stdscr, 0, 0, " RECEIVE BOOKS".ljust(w - 1), curses.A_REVERSE | curses.A_BOLD)
            common.put(stdscr, 2, 2, "On a phone or laptop on the same Wi-Fi, open:")
            y = 4
            for url in urls[:3]:
                common.put(stdscr, y, 4, url, common.color(common.CYAN) | curses.A_BOLD)
                y += 1
            common.put(stdscr, y + 1, 2, "and type this code:")
            common.put(stdscr, y + 1, 22, f" {receiver.code} ", curses.A_REVERSE | curses.A_BOLD)
            y += 3
            with receiver.lock:
                got = list(receiver.received)
                bad = receiver.failures
            common.put(stdscr, y, 2, f"Received ({len(got)}):", curses.A_BOLD)
            for i, name in enumerate(got[-(h - y - 4):]):
                common.put(stdscr, y + 1 + i, 4, name, common.color(common.GREEN))
            if bad:
                common.put(stdscr, h - 2, 2, f"{bad} wrong code attempt(s)", common.color(common.RED))
            common.put(stdscr, h - 1, 0, " The page stays open until you leave this screen.   q back",
                       curses.A_DIM)
            stdscr.refresh()
            if stdscr.getch() in (ord("q"), 27):
                break
    finally:
        receiver.stop()

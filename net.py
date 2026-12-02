"""Encrypted team network: chat messages, online list and help alerts.

Decks on the same Wi-Fi find each other by UDP broadcast. Decks elsewhere
(working from home) are reached directly by name or IP through a private VPN
such as Tailscale: list them with /peers in the chat. Packets are encrypted
with AES-256-GCM using a key derived from the team passphrase, so people on
the same network without the passphrase can neither read nor fake messages.

A background thread listens all the time, so a help request pops up on every
deck whatever screen it is showing.
"""
import collections
import curses
import hashlib
import json
import os
import socket
import threading
import time
import uuid

import common

PORT = int(os.environ.get("DECK_CHAT_PORT", "50505"))
HELLO_EVERY = 10
PEER_TIMEOUT = 35
MAX_LEN = 400
MAGIC = b"DK2"
SALT = b"cyberdeck-team-chat-v2"
LOG = os.path.join(common.DATA, "chat.log")


def derive_key(passphrase):
    return hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), SALT, 200_000, 32)


def fingerprint(key):
    """Short code to check that every deck uses the same passphrase."""
    return hashlib.sha256(b"fp" + key).hexdigest()[:4]


def seal(key, data):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = os.urandom(12)
    return MAGIC + nonce + AESGCM(key).encrypt(nonce, data, MAGIC)


def unseal(key, packet):
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if len(packet) < len(MAGIC) + 12 + 16 or not packet.startswith(MAGIC):
        return None
    nonce = packet[len(MAGIC): len(MAGIC) + 12]
    try:
        return AESGCM(key).decrypt(nonce, packet[len(MAGIC) + 12:], MAGIC)
    except InvalidTag:
        return None


def log_line(name, text):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M')}\t{name}\t{text}\n")
        os.chmod(LOG, 0o600)
    except OSError:
        pass


class Hub:
    def __init__(self):
        self.lock = threading.Lock()
        self.lines = collections.deque(maxlen=300)   # (color, text, dim)
        self.peers = {}                              # name -> last seen
        self.alerts = collections.deque()            # (kind, name, text)
        self.count = 0                               # lines added so far
        self.unread = 0
        self.bad_packets = 0
        self.error = None
        self.key = None
        self.sock = None
        self.running = False
        self.mine, self.seen = set(), set()
        self.targets = []          # resolved IPs of decks outside this Wi-Fi
        self.game_listener = None  # OVERDUE! team games get their own messages
        self._resolved_at = -1e9
        settings = common.load_json("settings.json", {})
        self.nick = settings.get("nick") or socket.gethostname()
        self._load_history()

    # ---------- setup
    def has_key(self):
        return bool(common.load_json("settings.json", {}).get("team_key"))

    def set_passphrase(self, passphrase):
        key = derive_key(passphrase)
        settings = common.load_json("settings.json", {})
        settings["team_key"] = key.hex()
        common.save_json("settings.json", settings)
        self.key = key
        self.bad_packets = 0
        self.add(common.YELLOW, f"* team key set, code #{fingerprint(key)}: check it matches the other decks")

    def start(self):
        if self.running:
            return True
        try:
            import cryptography  # noqa: F401
        except ImportError:
            self.error = "encryption library missing: sudo apt install python3-cryptography"
            return False
        hexkey = common.load_json("settings.json", {}).get("team_key")
        if not hexkey:
            self.error = "no team passphrase set yet (open Chat to set it)"
            return False
        self.key = bytes.fromhex(hexkey)
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            s.bind(("", PORT))
            s.settimeout(1.0)
        except OSError as e:
            self.error = f"network error: {e}"
            return False
        self.sock, self.running, self.error = s, True, None
        threading.Thread(target=self._loop, daemon=True).start()
        return True

    def stop(self):
        if self.running:
            self.send("bye")
            self.running = False

    # ---------- state helpers
    def code(self):
        return fingerprint(self.key) if self.key else "----"

    def add(self, color, text, dim=False):
        with self.lock:
            self.lines.append((color, text, dim))
            self.count += 1

    def online(self):
        now = time.monotonic()
        with self.lock:
            for name in [n for n, t in self.peers.items() if now - t > PEER_TIMEOUT]:
                del self.peers[name]
            return sorted(self.peers)

    def pop_alert(self):
        with self.lock:
            return self.alerts.popleft() if self.alerts else None

    def set_nick(self, nick):
        self.nick = nick
        settings = common.load_json("settings.json", {})
        settings["nick"] = nick
        common.save_json("settings.json", settings)
        self.send("hello")

    def _load_history(self, limit=50):
        try:
            with open(LOG, encoding="utf-8") as f:
                for raw in f.readlines()[-limit:]:
                    parts = raw.rstrip("\n").split("\t", 2)
                    if len(parts) == 3:
                        self.lines.append((common.WHITE, f"[{parts[0][-5:]}] {parts[1]}: {parts[2]}", True))
        except OSError:
            pass

    # ---------- network
    def send(self, kind, text="", **extra):
        if not self.running:
            return self.error or "chat is not running"
        mid = uuid.uuid4().hex[:12]
        self.mine.add(mid)
        body = {"v": 2, "id": mid, "from": self.nick, "kind": kind,
                "text": text[:MAX_LEN], "t": time.time(), **extra}
        packet = seal(self.key, json.dumps(body).encode("utf-8"))
        sent, error = 0, None
        # 1) everyone on this Wi-Fi, 2) each remote deck (VPN, e.g. Tailscale)
        for addr in ["<broadcast>"] + list(self.targets):
            try:
                self.sock.sendto(packet, (addr, PORT))
                sent += 1
            except OSError as e:
                error = e
        if sent:
            return None
        return f"not sent: {getattr(error, 'strerror', None) or error} (is Wi-Fi connected?)"

    def get_peers(self):
        return common.load_json("settings.json", {}).get("peers", [])

    def set_peers(self, names):
        settings = common.load_json("settings.json", {})
        settings["peers"] = names
        common.save_json("settings.json", settings)
        self._resolved_at = -1e9   # resolve again on the next loop

    def _resolve_peers(self):
        """Look up remote deck names (runs in the background thread only)."""
        ips = []
        for name in self.get_peers():
            try:
                ips.append(socket.gethostbyname(name))
            except OSError:
                pass
        self.targets = ips
        self._resolved_at = time.monotonic()

    def _loop(self):
        last_hello = 0.0
        while self.running:
            now = time.monotonic()
            if now - self._resolved_at > 60:
                self._resolve_peers()
            if now - last_hello > HELLO_EVERY:
                self.send("hello")
                last_hello = now
            try:
                data, _addr = self.sock.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                time.sleep(1)
                continue
            plain = unseal(self.key, data)
            if plain is None:
                with self.lock:
                    self.bad_packets += 1   # someone with a different passphrase
                continue
            try:
                msg = json.loads(plain.decode("utf-8"))
            except ValueError:
                continue
            if not isinstance(msg, dict):
                continue
            self._handle(msg)
        try:
            self.sock.close()
        except OSError:
            pass

    def _handle(self, msg):
        mid = msg.get("id")
        if mid in self.mine or mid in self.seen:
            return
        self.seen.add(mid)
        name = str(msg.get("from", "?"))[:20]
        kind = msg.get("kind")
        text = str(msg.get("text", ""))[:MAX_LEN]
        stamp = time.strftime("%H:%M")
        with self.lock:
            new = name not in self.peers
            self.peers[name] = time.monotonic()
        if isinstance(kind, str) and kind.startswith("od_"):
            listener = self.game_listener
            if listener:
                listener(dict(msg, **{"from": name}))
            return
        if kind == "bye":
            with self.lock:
                self.peers.pop(name, None)
            self.add(common.YELLOW, f"* {name} left")
            return
        if new:
            self.add(common.YELLOW, f"* {name} is online")
        if kind == "msg":
            self.add(common.CYAN, f"[{stamp}] {name}: {text}")
            log_line(name, text)
            with self.lock:
                self.unread += 1
        elif kind == "sos":
            self.add(common.RED, f"[{stamp}] !! {name} NEEDS HELP: {text or '(no details)'}")
            log_line(name, "NEEDS HELP: " + text)
            with self.lock:
                self.alerts.append(("sos", name, text))
                self.unread += 1
        elif kind == "ack":
            self.add(common.GREEN, f"[{stamp}] {name} is coming to help {msg.get('to', '?')}")
            if msg.get("to") == self.nick:
                with self.lock:
                    self.alerts.append(("ack", name, ""))


HUB = Hub()


def ask_for_help(stdscr):
    """The 'help' button: send a help request to every deck."""
    if not HUB.running and not ensure_started(stdscr):
        return
    text = common.prompt(stdscr, "ASK THE TEAM FOR HELP",
                         "What do you need? (optional, Enter to send)")
    if text is None:
        return
    err = HUB.send("sos", text)
    peers = HUB.online()
    if err:
        msg, color = err, common.RED
    else:
        msg = f"Help request sent to {len(peers)} deck(s) online." if peers else \
              "Help request sent, but no other deck is online right now."
        color = common.GREEN
        HUB.add(common.RED, f"[{time.strftime('%H:%M')}] !! you asked for help: {text or '(no details)'}")
    common.notice(stdscr, msg, color)


def ensure_started(stdscr):
    """Start the hub, asking for the team passphrase the first time."""
    if HUB.running:
        return True
    if not common.load_json("settings.json", {}).get("nick"):
        ask_name(stdscr)
    if not HUB.has_key():
        if not change_passphrase(stdscr):
            return False
    if not HUB.start():
        common.notice(stdscr, HUB.error, common.RED)
        return False
    return True


def clean_name(text):
    """A display name: printable, no spaces at the ends, at most 20 characters."""
    return "".join(ch for ch in str(text) if ch.isprintable()).strip()[:20]


def ask_name(stdscr):
    """First start: whose deck is this? (Esc keeps the Pi's network name.)"""
    name = common.prompt(stdscr, "WHOSE DECK IS THIS?",
                         "Type your name. The team sees it in the chat, help alerts and games.",
                         max_len=20)
    name = clean_name(name or "")
    if name:
        HUB.nick = name
        settings = common.load_json("settings.json", {})
        settings["nick"] = name
        common.save_json("settings.json", settings)


def change_passphrase(stdscr):
    phrase = common.prompt(
        stdscr, "TEAM PASSPHRASE",
        "Type the team passphrase. Every deck must use exactly the same one (8+ characters).",
        secret=True)
    if phrase is None:
        return False
    if len(phrase) < 8:
        common.notice(stdscr, "Too short: use at least 8 characters.", common.RED)
        return False
    common.notice(stdscr, "Securing the key, a few seconds...", common.YELLOW, wait=False)
    HUB.set_passphrase(phrase)
    return True


def check_alert(stdscr, restore_timeout):
    """Show any pending help alert full-screen. Returns True if one was shown."""
    alert = HUB.pop_alert()
    if not alert:
        return False
    kind, name, text = alert
    h, w = stdscr.getmaxyx()
    if kind == "sos":
        lines = ["", "  HELP NEEDED  ", "", f"{name} is asking the team for help",
                 f'"{text}"' if text else "", "", "y = I'm coming    any other key = close", ""]
        color = common.RED
    else:
        lines = ["", "  ON THE WAY  ", "", f"{name} is coming to help you", "",
                 "press any key", ""]
        color = common.GREEN
    box_w = min(w - 2, max(len(line) for line in lines) + 6)
    top = max(0, (h - len(lines)) // 2)
    left = max(0, (w - box_w) // 2)
    attr = common.color(color) | curses.A_REVERSE | curses.A_BOLD
    for i, line in enumerate(lines):
        common.put(stdscr, top + i, left, line[: box_w].center(box_w), attr)
    stdscr.refresh()
    for _ in range(3):
        curses.beep()
    try:
        curses.flash()
    except curses.error:
        pass
    stdscr.timeout(-1)
    key = stdscr.getch()
    if kind == "sos" and key in (ord("y"), ord("Y")):
        HUB.send("ack", f"{HUB.nick} is coming", to=name)
        HUB.add(common.GREEN, f"[{time.strftime('%H:%M')}] you are going to help {name}")
    stdscr.timeout(restore_timeout)
    return True

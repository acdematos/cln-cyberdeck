#!/bin/sh
# Installs the deck app on a Raspberry Pi. Run from this folder:  sh install.sh
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST=/opt/deck

sudo mkdir -p "$DEST"
sudo cp "$SRC"/*.py "$SRC"/logo.txt "$SRC"/logo.png "$DEST"/
sudo chmod 755 "$DEST"/deck.py "$DEST"/twirl.py
sudo ln -sf "$DEST"/deck.py /usr/local/bin/deck
mkdir -p "$HOME/Books" "$HOME/.deck"

# Encryption for the chat (required)
python3 -c "import cryptography" 2>/dev/null || sudo apt-get install -y python3-cryptography

# PNG logo support (optional; text logos work without it)
if ! python3 -c "import PIL" 2>/dev/null; then
  sudo apt-get install -y python3-pil || echo "python3-pil not installed: use logo.txt instead of logo.png"
fi

# Open the deck menu automatically on the main screen after login
if ! grep -q "deck-autostart" "$HOME/.profile" 2>/dev/null; then
  cat >> "$HOME/.profile" <<'EOF'
# deck-autostart: open the deck menu on the main screen (tty1)
if [ "$(tty)" = "/dev/tty1" ] && [ -z "$DECK_STARTED" ]; then export DECK_STARTED=1; deck; fi
EOF
fi

echo "Installed. Type 'deck' to start it now, or reboot."

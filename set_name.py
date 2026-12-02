"""Set whose deck this is:  python3 /opt/deck/set_name.py Anna
Saves the name the team sees in the chat, help alerts and games."""
import sys

import common
import net

if len(sys.argv) < 2 or not net.clean_name(sys.argv[1]):
    sys.exit("usage: set_name.py NAME")
name = net.clean_name(" ".join(sys.argv[1:]))
settings = common.load_json("settings.json", {})
settings["nick"] = name
common.save_json("settings.json", settings)
print("This deck now belongs to", name)

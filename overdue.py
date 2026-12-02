"""OVERDUE!  A turn-based quest through the Library of Things.

Overnight, the borrowed tools and gadgets came alive and refused to go back on
their shelves. Lead the team down through the library's storage floors,
fix the rogue things, rescue lost items and face the Overdue Hoard.

One player moves the whole team. On each volunteer's turn you roll two dice to
move, and you get one action (fix, throw, zap, search...) before or after
moving. Then the rogue things take their turn.
"""
import curses
import os
import random
import time
import uuid
from collections import deque

import common
import net

MAP_W, MAP_H = 56, 21          # map area, rows 1..21 of an 80x24 screen
PANEL_X = 57
FLOORS = ["The Lending Floor", "The Repair Workshop", "Deep Storage"]

ROCK, WALL, FLOOR, DOOR, STAIRS, BOX = " ", "#", ".", "+", ">", "="
PASSABLE = {FLOOR, DOOR, STAIRS, BOX}

VOLUNTEERS = [
    dict(name="Annvil", role="Mastermind", ch="A", body=7, atk=2, dfn=3, color=common.CYAN, leader=True,
         tip="r: rally the team. Invents +1 tape a floor."),
    dict(name="Ankarang", role="Runner", ch="K", body=6, atk=2, dfn=2, color=common.GREEN, throw=True,
         tip="Fast. f: throws a tape measure."),
    dict(name="Yevolt", role="Codesmith", ch="Y", body=5, atk=1, dfn=2, color=common.MAGENTA, zap=True,
         tip="f: debug zap.  m: hotfix (heals)."),
    dict(name="Steffix", role="Pathfinder", ch="S", body=7, atk=2, dfn=3, color=common.YELLOW, spotter=True,
         tip="Shows the way: search clears rakes."),
    dict(name="Thorlocker", role="Quartermaster", ch="T", body=9, atk=3, dfn=4, color=common.BLUE, keeper=True,
         tip="Runs the stores. Toughest; double finds."),
]
THINGS = {
    "d": dict(name="dust bunny", move=7, atk=1, dfn=1, body=1, items=1),
    "c": dict(name="tangled cable", move=6, atk=2, dfn=1, body=1, items=1),
    "v": dict(name="runaway vacuum", move=6, atk=2, dfn=2, body=1, items=2),
    "m": dict(name="rusty lawnmower", move=4, atk=3, dfn=2, body=2, items=3),
    "W": dict(name="flat-pack wardrobe", move=4, atk=3, dfn=3, body=3, items=4),
    "O": dict(name="Overdue Hoard", move=5, atk=4, dfn=4, body=10, items=25),
}
FLOOR_THINGS = {1: "ddcc", 2: "ccvvdm", 3: "vvmmWc"}
LOST_ITEMS = ["a cordless drill", "a pasta maker", "a tent", "a ukulele", "a sewing machine",
              "a ladder", "a slow cooker", "a projector", "a pressure washer", "a jigsaw",
              "a carpet cleaner", "a telescope", "a dehydrator", "a bike pump", "a raclette set"]

INTRO = [
    "Overnight, the things in the Library of Things came alive.",
    "Nothing has been returned for weeks. Drills hide under benches,",
    "vacuums roam the corridors and cables tangle anyone who comes close.",
    "Deep in storage, the Overdue Hoard is pulling every borrowed thing",
    "into one enormous pile.",
    "",
    "Lead the five-person team down three floors. Fix the rogue things, rescue",
    "lost items and put the library back in order.",
]

HELP = [
    "HOW TO PLAY",
    "",
    "Each volunteer's turn: two dice set how many squares you can move,",
    "and you get ONE action, before or after moving.",
    "",
    "  Arrows      move one square (walk into a thing to fix it = attack)",
    "  f           Ankarang: throw tape measure  /  Yevolt: debug zap",
    "  m           Yevolt: hotfix (heals the most worn-out teammate)",
    "  s           search: in a room for lost items, in a corridor for rakes",
    "  t           use a roll of duct tape (heals 4) - shared by the team",
    "  r           Annvil: rally (once a floor) - the others heal 1, +3 moves",
    "  >           on the goods lift: take the whole team down",
    "  Space/Enter end this volunteer's turn",
    "  ?  help     q  leave the game",
    "",
    "Fixing: roll one die per attack point; 4+ is a hit. Things dodge on a 6,",
    "volunteers dodge on 5+. Every hit not dodged is one damage.",
    "",
    "= is a lost-property box. > goes down to the next floor (whole team).",
    "A volunteer at 0 goes home for a tea break. Fix the Overdue Hoard to win!",
]


SOLO_SAVE, TEAM_SAVE = "overdue_save.json", "overdue_team_save.json"


def saved_game(name):
    d = common.load_json(name, {})
    return d if d.get("version") == 1 and not d.get("over") else None


def clear_save(name):
    try:
        os.remove(os.path.join(common.DATA, name))
    except OSError:
        pass


def d6(rng, n):
    return [rng.randint(1, 6) for _ in range(n)]


class Quest:
    def __init__(self, rng=None, saved=None, save_name=None):
        self.rng = rng or random.Random()
        self.save_name = None
        self.items = 0            # score: lost items rescued
        self.tape = 0             # duct tape rolls (heal)
        self.floor = 0
        self.log = []
        self.team = [dict(v, x=0, y=0, hp=v["body"], max=v["body"], hero=True) for v in VOLUNTEERS]
        self.over = None          # None, "won" or "lost"
        if saved:
            self.load(saved)
        else:
            self.new_floor()
        self.save_name = save_name
        self.autosave()

    # ------------------------------------------------------------- saving
    FIELDS = ("items", "tape", "floor", "log", "over", "zaps", "kits", "rallies", "turn", "steps", "dice", "acted")

    def to_dict(self):
        d = {k: getattr(self, k) for k in self.FIELDS}
        d.update(version=1, grid=["".join(r) for r in self.grid], rooms=self.rooms,
                 corridor=sorted(self.corridor), rakes=sorted(self.rakes), rakes_seen=sorted(self.rakes_seen),
                 seen=sorted(self.seen), searched=sorted(self.searched),
                 bonus={str(k): v for k, v in self.bonus.items()}, things=self.things,
                 team=[{k: v[k] for k in ("x", "y", "hp", "max", "gone") if k in v} for v in self.team],
                 owners=getattr(self, "owners", None), rng=self.rng.getstate())
        return d

    def load(self, d):
        for k in self.FIELDS:
            setattr(self, k, d[k])
        self.grid = [list(r) for r in d["grid"]]
        self.rooms = [tuple(r) for r in d["rooms"]]
        self.room_of = {(xx, yy): i for i, (x, y, w, h) in enumerate(self.rooms)
                        for yy in range(y, y + h) for xx in range(x, x + w)}
        self.corridor = {tuple(p) for p in d["corridor"]}
        self.rakes = {tuple(p) for p in d["rakes"]}
        self.rakes_seen = {tuple(p) for p in d["rakes_seen"]}
        self.seen = {tuple(p) for p in d["seen"]}
        self.searched = set(d["searched"])
        self.bonus = {int(k): v for k, v in d["bonus"].items()}
        self.things = d["things"]
        for v, saved in zip(self.team, d["team"]):
            v.update(saved)
        if d.get("owners"):
            self.owners = d["owners"]
        st = d["rng"]
        self.rng.setstate((st[0], tuple(st[1]), st[2]))
        self.update_sight()

    def autosave(self):
        """Saved at the start of every turn, so a flat battery loses one move at most."""
        if not self.save_name:
            return
        if self.over:
            clear_save(self.save_name)
        else:
            common.save_json(self.save_name, self.to_dict())

    # ------------------------------------------------------------- map
    def new_floor(self):
        for _ in range(50):
            if self._generate():
                break
        self.seen = set()
        self.searched = set()
        self.zaps, self.kits, self.rallies = 3, 2, 1
        self.bonus = {}
        if self.team[0]["hp"] > 0:
            self.tape += 1
            self.say("Annvil invents a new gadget: +1 duct tape.")
        self.turn = 0
        self.say(f"Floor {self.floor + 1}: {FLOORS[self.floor]}.")
        self.start_turn()

    def _generate(self):
        rng = self.rng
        g = [[ROCK] * MAP_W for _ in range(MAP_H)]
        rooms = []
        for _ in range(400):
            if len(rooms) >= 9:
                break
            w, h = rng.randint(5, 11), rng.randint(3, 6)
            x, y = rng.randint(1, MAP_W - w - 2), rng.randint(1, MAP_H - h - 2)
            if any(x - 3 < rx + rw and rx - 3 < x + w and y - 3 < ry + rh and ry - 3 < y + h
                   for rx, ry, rw, rh in rooms):
                continue
            rooms.append((x, y, w, h))
        if len(rooms) < 5:
            return False
        rooms.sort()
        self.room_of = {}
        for i, (x, y, w, h) in enumerate(rooms):
            for yy in range(y, y + h):
                for xx in range(x, x + w):
                    g[yy][xx] = FLOOR
                    self.room_of[(xx, yy)] = i
        corridor = set()

        def dig(a, b):
            (ax, ay), (bx, by) = a, b
            pts = []
            if rng.random() < 0.5:
                pts += [(x, ay) for x in range(min(ax, bx), max(ax, bx) + 1)]
                pts += [(bx, y) for y in range(min(ay, by), max(ay, by) + 1)]
            else:
                pts += [(ax, y) for y in range(min(ay, by), max(ay, by) + 1)]
                pts += [(x, by) for x in range(min(ax, bx), max(ax, bx) + 1)]
            for p in pts:
                if p not in self.room_of:
                    g[p[1]][p[0]] = FLOOR
                    corridor.add(p)

        centre = [(x + w // 2, y + h // 2) for x, y, w, h in rooms]
        for i in range(len(rooms) - 1):
            dig(centre[i], centre[i + 1])
        for _ in range(2):
            i, j = rng.sample(range(len(rooms)), 2)
            dig(centre[i], centre[j])
        # doors: corridor squares touching a room
        for x, y in corridor:
            if any((x + dx, y + dy) in self.room_of for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                g[y][x] = DOOR
        # walls around everything walkable
        for y in range(MAP_H):
            for x in range(MAP_W):
                if g[y][x] == ROCK and any(0 <= y + dy < MAP_H and 0 <= x + dx < MAP_W
                                           and g[y + dy][x + dx] in PASSABLE
                                           for dy in (-1, 0, 1) for dx in (-1, 0, 1)):
                    g[y][x] = WALL
        self.grid, self.rooms, self.corridor = g, rooms, corridor

        # volunteers start in the first room
        x0, y0, w0, h0 = rooms[0]
        spots = [(x, y) for y in range(y0, y0 + h0) for x in range(x0, x0 + w0)]
        rng.shuffle(spots)
        for v, (x, y) in zip(self.team, spots):
            v["x"], v["y"] = x, y
        # farthest room holds the stairs (or the Hoard on the last floor)
        dist = self.distances(centre[0])
        far = max(range(1, len(rooms)), key=lambda i: dist.get(centre[i], -1))
        self.things = []
        if self.floor < len(FLOORS) - 1:
            g[centre[far][1]][centre[far][0]] = STAIRS
        else:
            self.spawn("O", *centre[far])
        for i, (x, y, w, h) in enumerate(rooms[1:], start=1):
            free = [(xx, yy) for yy in range(y, y + h) for xx in range(x, x + w)
                    if g[yy][xx] == FLOOR and not self.unit_at(xx, yy)]
            rng.shuffle(free)
            pool = FLOOR_THINGS[self.floor + 1]
            for _ in range(rng.randint(1, 2) + (1 if i == far else 0) + min(self.floor, 1)):
                if free:
                    self.spawn(rng.choice(pool), *free.pop())
            if free and rng.random() < 0.45:
                bx, by = free.pop()
                g[by][bx] = BOX
        self.rakes = set(rng.sample(sorted(corridor), min(len(corridor) // 12, 6)))
        self.rakes_seen = set()
        return True

    def spawn(self, kind, x, y):
        t = dict(THINGS[kind], ch=kind, x=x, y=y, hero=False)
        t["hp"] = t["body"]
        self.things.append(t)
        return t

    def tile(self, x, y):
        return self.grid[y][x] if 0 <= x < MAP_W and 0 <= y < MAP_H else ROCK

    def unit_at(self, x, y):
        for u in self.alive() + self.things:
            if u["x"] == x and u["y"] == y:
                return u
        return None

    def alive(self):
        return [v for v in self.team if v["hp"] > 0]

    def distances(self, start):
        dist, q = {start: 0}, deque([start])
        while q:
            x, y = q.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                p = (x + dx, y + dy)
                if p not in dist and self.tile(*p) in PASSABLE:
                    dist[p] = dist[(x, y)] + 1
                    q.append(p)
        return dist

    # ------------------------------------------------------------- sight
    def clear_line(self, a, b):
        (x0, y0), (x1, y1) = a, b
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err = dx + dy
        while (x0, y0) != (x1, y1):
            if (x0, y0) != a and self.tile(x0, y0) not in PASSABLE:
                return False
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy
        return True

    def sees(self, v, x, y, reach=8):
        if max(abs(v["x"] - x), abs(v["y"] - y)) > reach:
            return False
        room = self.room_of.get((v["x"], v["y"]))
        if room is not None:
            rx, ry, rw, rh = self.rooms[room]
            if rx - 1 <= x <= rx + rw and ry - 1 <= y <= ry + rh:
                return True
        return self.clear_line((v["x"], v["y"]), (x, y))

    def update_sight(self):
        vis = set()
        for v in self.alive():
            for y in range(max(0, v["y"] - 8), min(MAP_H, v["y"] + 9)):
                for x in range(max(0, v["x"] - 8), min(MAP_W, v["x"] + 9)):
                    if self.sees(v, x, y):
                        vis.add((x, y))
        # walls next to anything in view are in view too
        for x, y in list(vis):
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if self.tile(x + dx, y + dy) == WALL:
                        vis.add((x + dx, y + dy))
        self.visible = vis
        self.seen |= vis
        for t in self.things:
            if (t["x"], t["y"]) in vis:
                t["awake"] = True

    def visible_things(self, v):
        return [t for t in self.things if self.sees(v, t["x"], t["y"])]

    # ------------------------------------------------------------- turns
    def say(self, text):
        self.log.append(text)
        self.log = self.log[-40:]

    @property
    def hero(self):
        return self.team[self.turn]

    def start_turn(self):
        while self.turn < len(self.team) and self.team[self.turn]["hp"] <= 0:
            self.turn += 1
        if self.turn >= len(self.team):
            self.things_turn()
            self.turn = 0
            if self.over:
                return
            self.start_turn()
            return
        self.dice = d6(self.rng, 2)
        self.steps = sum(self.dice) + self.bonus.pop(self.turn, 0)
        self.acted = False
        self.update_sight()
        self.autosave()

    def end_turn(self):
        self.turn += 1
        self.start_turn()

    def step(self, dx, dy):
        """Move the current volunteer, or fix the thing in that square. Returns a message or None."""
        v = self.hero
        x, y = v["x"] + dx, v["y"] + dy
        other = self.unit_at(x, y)
        if other and not other["hero"]:
            if self.acted:
                return "You've already used this turn's action."
            self.acted = True
            self.fight(v, other)
            return None
        if other or self.tile(x, y) not in PASSABLE:
            return None
        if self.steps <= 0:
            return "No moves left - press Space to end the turn."
        v["x"], v["y"] = x, y
        self.steps -= 1
        if (x, y) in self.rakes:
            self.rakes.discard((x, y))
            self.steps = 0
            v["hp"] -= 1
            self.say(f"{v['name']} steps on a rake! Bonk. -1")
            self.check_team()
        if self.tile(x, y) == BOX:
            self.grid[y][x] = FLOOR
            if self.rng.random() < 0.3:
                self.tape += 1
                self.say(f"{v['name']} finds a roll of duct tape in a lost-property box.")
            else:
                self.rescue(v, self.rng.randint(1, 3), "lost-property box")
        self.update_sight()
        return None

    def rescue(self, v, n, where):
        self.items += n
        what = self.rng.choice(LOST_ITEMS)
        extra = f" and {n - 1} more" if n > 1 else ""
        self.say(f"{v['name']} rescues {what}{extra} from the {where}.")

    def fight(self, a, b, dice=None, verb="fixes"):
        hits = sum(r >= 4 for r in d6(self.rng, dice or a["atk"]))
        dodge_on = 5 if b["hero"] else 6
        dodged = sum(r >= dodge_on for r in d6(self.rng, b["dfn"]))
        dmg = max(0, hits - dodged)
        b["hp"] -= dmg
        name_a = a["name"] if a["hero"] else f"The {a['name']}"
        name_b = b["name"] if b["hero"] else f"the {b['name']}"
        if dmg == 0:
            self.say(f"{name_a} misses {name_b} ({hits} hit, {dodged} dodged).")
        else:
            self.say(f"{name_a} {verb} {name_b}: {dmg} damage.")
        self.after_hit(b, a)

    def after_hit(self, b, by):
        if b["hero"]:
            self.check_team()
        elif b["hp"] <= 0:
            self.things.remove(b)
            if b["ch"] == "O":
                self.items += b["items"]
                self.say("The Overdue Hoard collapses into neat, returnable piles!")
                self.over = "won"
            else:
                self.items += b["items"]
                self.say(f"The {b['name']} is fixed and back on its shelf! +{b['items']} items")

    def check_team(self):
        for v in self.team:
            if v["hp"] <= 0 and not v.get("gone"):
                v["hp"], v["gone"] = 0, True
                self.say(f"{v['name']} is worn out and goes home for a tea break.")
        if not self.alive():
            self.over = "lost"

    def nearest_target(self, v):
        seen = self.visible_things(v)
        if not seen:
            return None
        return min(seen, key=lambda t: abs(t["x"] - v["x"]) + abs(t["y"] - v["y"]))

    def ranged(self):
        v = self.hero
        if not (v.get("throw") or v.get("zap")):
            return f"{v['name']} has nothing to throw. Walk into a thing to fix it."
        if self.acted:
            return "You've already used this turn's action."
        t = self.nearest_target(v)
        if not t:
            return "No rogue things in sight."
        if v.get("zap"):
            if self.zaps <= 0:
                return "No debug zaps left on this floor."
            self.zaps -= 1
            self.acted = True
            t["hp"] -= 2
            self.say(f"{v['name']} debugs the {t['name']}: 2 damage.")
            self.after_hit(t, v)
        else:
            self.acted = True
            self.fight(v, t, dice=2, verb="lassoes")
        return None

    def mend(self):
        v = self.hero
        if not v.get("zap"):
            return "Only the Codesmith can ship a hotfix."
        if self.acted:
            return "You've already used this turn's action."
        if self.kits <= 0:
            return "No hotfixes left on this floor."
        hurt = min(self.alive(), key=lambda h: h["hp"] - h["max"])
        if hurt["hp"] >= hurt["max"]:
            return "Everyone is in good shape."
        self.kits -= 1
        self.acted = True
        hurt["hp"] = min(hurt["max"], hurt["hp"] + 4)
        self.say(f"{v['name']} ships a hotfix for {hurt['name']}. +4")
        return None

    def rally(self):
        v = self.hero
        if not v.get("leader"):
            return "Only the Mastermind can rally the team."
        if self.acted:
            return "You've already used this turn's action."
        if self.rallies <= 0:
            return "Annvil has already rallied the team on this floor."
        self.rallies -= 1
        self.acted = True
        for i, o in enumerate(self.team):
            if o is not v and o["hp"] > 0:
                o["hp"] = min(o["max"], o["hp"] + 1)
                self.bonus[i] = self.bonus.get(i, 0) + 3
        self.say("Annvil rallies the team: everyone heals 1 and gets +3 moves next turn!")
        return None

    def tape_up(self):
        v = self.hero
        if self.tape <= 0:
            return "No duct tape left."
        if v["hp"] >= v["max"]:
            return f"{v['name']} doesn't need it yet."
        self.tape -= 1
        v["hp"] = min(v["max"], v["hp"] + 4)
        self.say(f"{v['name']} tapes everything back together. +4")
        return None

    def search(self):
        v = self.hero
        if self.acted:
            return "You've already used this turn's action."
        if self.visible_things(v):
            return "Not with rogue things watching!"
        self.acted = True
        near = {r for r in self.rakes if self.sees(v, *r, reach=6)}
        if near:
            if v.get("spotter"):
                self.rakes -= near
                self.say(f"{v['name']} spots {len(near)} loose rake(s) and hangs them back up.")
            else:
                self.rakes_seen |= near
                self.say(f"{v['name']} spots {len(near)} rake(s) on the floor. Mind your step.")
        room = self.room_of.get((v["x"], v["y"]))
        if room is None:
            if not near:
                self.say(f"{v['name']} checks the corridor. Nothing.")
            return None
        if room in self.searched:
            self.say("This room has already been searched.")
            return None
        self.searched.add(room)
        r = self.rng.random()
        if r < 0.4:
            n = self.rng.randint(1, 3) * (2 if v.get("keeper") else 1)
            self.rescue(v, n, "shelves")
        elif r < 0.55:
            self.tape += 1
            self.say(f"{v['name']} finds a roll of duct tape.")
        elif r < 0.75:
            spots = [(v["x"] + dx, v["y"] + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
            spots = [p for p in spots if self.tile(*p) in PASSABLE and not self.unit_at(*p)]
            if spots:
                t = self.spawn(self.rng.choice(FLOOR_THINGS[self.floor + 1][:3]), *spots[0])
                t["awake"] = True
                self.say(f"A {t['name']} jumps out from behind a shelf!")
        else:
            self.say(f"{v['name']} searches the shelves. Just dust.")
        return None

    def can_descend(self):
        v = self.hero
        return self.tile(v["x"], v["y"]) == STAIRS

    def descend(self):
        self.floor += 1
        for v in self.alive():
            v["hp"] = min(v["max"], v["hp"] + 2)
        self.say("The team takes the goods lift down. Everyone catches their breath (+2).")
        self.new_floor()

    def things_turn(self):
        self.update_sight()
        for t in list(self.things):
            if not t.get("awake") or self.over:
                continue
            targets = self.alive()
            if not targets:
                return
            if not self.adjacent_hero(t):
                self.walk(t)
            v = self.adjacent_hero(t)
            if v:
                self.fight(t, v, verb="clobbers")

    def adjacent_hero(self, t):
        for v in self.alive():
            if abs(v["x"] - t["x"]) + abs(v["y"] - t["y"]) == 1:
                return v
        return None

    def walk(self, t):
        goal = {(v["x"] + dx, v["y"] + dy) for v in self.alive()
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))}
        start = (t["x"], t["y"])
        prev, q = {start: None}, deque([start])
        found = None
        while q:
            p = q.popleft()
            if p in goal and p != start:
                found = p
                break
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (p[0] + dx, p[1] + dy)
                if n not in prev and self.tile(*n) in PASSABLE and not self.unit_at(*n):
                    prev[n] = p
                    q.append(n)
        if not found:
            return
        path = []
        while found != start:
            path.append(found)
            found = prev[found]
        path.reverse()
        for p in path[: t["move"]]:
            t["x"], t["y"] = p
            if self.adjacent_hero(t):
                break


# ------------------------------------------------------------------ drawing
TILE_STYLE = {WALL: (common.BLUE, curses.A_BOLD), DOOR: (common.YELLOW, 0),
              STAIRS: (common.GREEN, curses.A_BOLD), BOX: (common.YELLOW, curses.A_BOLD)}


def draw(stdscr, q, msg="", who=""):
    stdscr.erase()
    h, w = stdscr.getmaxyx()
    title = f" OVERDUE!  Library of Things   Floor {q.floor + 1}/3: {FLOORS[q.floor]}"
    common.put(stdscr, 0, 0, title.ljust(w), curses.A_REVERSE | curses.A_BOLD)
    if who.startswith("YOUR TURN") and not q.over:
        common.put(stdscr, 0, w - 12, " YOUR TURN ", common.color(common.GREEN) | curses.A_REVERSE | curses.A_BOLD)
    for y in range(MAP_H):
        for x in range(MAP_W):
            if (x, y) not in q.seen:
                continue
            ch = q.grid[y][x]
            if (x, y) in q.rakes_seen and (x, y) in q.rakes:
                ch = "^"
            pair, attr = TILE_STYLE.get(ch, (common.BASE, 0))
            if ch == "^":
                pair, attr = common.RED, curses.A_BOLD
            if (x, y) not in q.visible:
                attr |= curses.A_DIM
            common.put(stdscr, 1 + y, x, ch, common.color(pair) | attr)
    for t in q.things:
        if (t["x"], t["y"]) in q.visible:
            attr = common.color(common.RED) | curses.A_BOLD
            if t["ch"] == "O":
                attr |= curses.A_REVERSE
            common.put(stdscr, 1 + t["y"], t["x"], t["ch"], attr)
    for i, v in enumerate(q.team):
        if v["hp"] > 0:
            attr = common.color(v["color"]) | curses.A_BOLD
            if i == q.turn and not q.over:
                attr |= curses.A_REVERSE
            common.put(stdscr, 1 + v["y"], v["x"], v["ch"], attr)

    # side panel
    px, y = PANEL_X, 1
    common.put(stdscr, y, px, f"Items rescued {q.items:>4}", common.color(common.GREEN) | curses.A_BOLD)
    common.put(stdscr, y + 1, px, f"Duct tape     {q.tape:>4}")
    y += 3
    for i, v in enumerate(q.team):
        mark = ">" if i == q.turn and not q.over else " "
        hp = f"{v['hp']}/{v['max']}" if v["hp"] > 0 else "tea"
        attr = common.color(v["color"]) | (curses.A_BOLD if v["hp"] > 0 else curses.A_DIM)
        common.put(stdscr, y, px, f"{mark}{v['ch']} {v['name']:<10} {hp:>6}", attr)
        y += 1
    common.put(stdscr, y, px, f"  zaps {q.zaps}  hotfixes {q.kits}", curses.A_DIM)
    y += 2
    common.put(stdscr, y, px, "-" * 22, curses.A_DIM)
    y += 1
    room = h - 3 - y
    lines = []
    for text in q.log:
        lines += wrap(text, 22)
    for i, line in enumerate(lines[-room:] if room > 0 else []):
        common.put(stdscr, y + i, px, line)

    # status + keys
    if q.over:
        status = "  Everyone went home." if q.over == "lost" else "  The library is back in order!"
        status += "  Press any key."
    else:
        v = q.hero
        status = (f" {who}{v['name']}: moves {q.steps} (rolled {q.dice[0]}+{q.dice[1]})"
                  f"  action: {'used' if q.acted else 'ready'}")
    common.put(stdscr, h - 2, 0, (msg or status).ljust(w), common.color(common.YELLOW) | curses.A_BOLD
               if msg else curses.A_BOLD)
    keys = " arrows:move/fix f:throw m:mend r:rally s:search t:tape >:lift Spc:end ?:help"
    common.put(stdscr, h - 1, 0, keys, curses.A_DIM)
    stdscr.refresh()


def wrap(text, width):
    out, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            out.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    if line:
        out.append(line)
    return out


def page(stdscr, lines, footer="press any key"):
    stdscr.erase()
    h, w = stdscr.getmaxyx()
    top = max(0, (h - len(lines) - 2) // 2)
    for i, line in enumerate(lines):
        attr = curses.A_BOLD if i == 0 else 0
        common.put(stdscr, top + i, max(0, (w - 72) // 2), line, attr)
    common.center(stdscr, top + len(lines) + 1, footer, curses.A_DIM)
    stdscr.refresh()
    return wait_key(stdscr)


def wait_key(stdscr):
    stdscr.timeout(500)
    while True:
        net.check_alert(stdscr, 500)
        k = stdscr.getch()
        if k != -1:
            return k


def title(stdscr, best):
    lines = ["O V E R D U E !      a quest through the Library of Things", ""] + INTRO + [""]
    lines += [f"  {v['ch']}  {v['name']:<10} {v['role']:<13} {v['tip']}" for v in VOLUNTEERS]
    lines += ["", f"Most items ever rescued: {best}"]
    save = saved_game(SOLO_SAVE)
    if save:
        lines += [f"Saved quest: floor {save['floor'] + 1}/3, {save['items']} items rescued"]
        return page(stdscr, lines, "c = continue   Enter = new quest   p = play together   ? = help   q = back")
    return page(stdscr, lines, "Enter = new quest   p = play together   ? = how to play   q = back")


def apply_key(q, k):
    """One key press for the volunteer whose turn it is. Returns a message or ''."""
    move = {curses.KEY_UP: (0, -1), curses.KEY_DOWN: (0, 1),
            curses.KEY_LEFT: (-1, 0), curses.KEY_RIGHT: (1, 0)}.get(k)
    if move:
        msg = q.step(*move) or ""
        if not msg and q.can_descend():
            msg = "On the goods lift: press > to take the whole team down."
        return msg
    if k == ord(">"):
        if not q.can_descend():
            return "Find the goods lift (>) first."
        q.descend()
        return ""
    action = {ord("f"): q.ranged, ord("m"): q.mend, ord("s"): q.search,
              ord("t"): q.tape_up, ord("r"): q.rally}.get(k)
    if action:
        return action() or ""
    if k in (ord(" "), 10, 13, curses.KEY_ENTER):
        q.end_turn()
    return ""


GAME_KEYS = {curses.KEY_UP, curses.KEY_DOWN, curses.KEY_LEFT, curses.KEY_RIGHT,
             ord(">"), ord("f"), ord("m"), ord("s"), ord("t"), ord("r"), ord(" "), 10, 13, curses.KEY_ENTER}


def run(stdscr, rng=None, link=None):
    curses.curs_set(0)
    best = common.load_json("overdue.json", {}).get("best", 0)
    while True:
        h, w = stdscr.getmaxyx()
        if h < 24 or w < 80:
            common.notice(stdscr, "OVERDUE! needs the full 80x24 screen")
            return
        k = title(stdscr, best)
        if k in (ord("q"), 27):
            return
        if k == ord("?"):
            page(stdscr, HELP)
            continue
        if k == ord("p"):
            items = together(stdscr, rng, link)
        elif k == ord("c") and saved_game(SOLO_SAVE):
            q = Quest(rng, saved=saved_game(SOLO_SAVE), save_name=SOLO_SAVE)
            play(stdscr, q)
            items = q.items if q.over else 0
        elif k in (10, 13, curses.KEY_ENTER, ord(" ")):
            if saved_game(SOLO_SAVE):
                k2 = page(stdscr, ["START A NEW QUEST?", "", "Your saved quest will be replaced."],
                          "y = start new   any other key = back")
                if k2 not in (ord("y"), ord("Y")):
                    continue
            q = Quest(rng, save_name=SOLO_SAVE)
            play(stdscr, q)
            items = q.items if q.over else 0
        else:
            continue
        if items and items > best:
            best = items
            common.save_json("overdue.json", {"best": best})


def end_page(stdscr, over, items):
    page(stdscr, ["THE LIBRARY IS BACK IN ORDER!" if over == "won" else "EVERYONE WENT HOME",
                  "", f"Items rescued: {items}",
                  "", "Thanks for volunteering." if over == "won"
                  else "The things are still loose. Try again tomorrow?"])


def play(stdscr, q):
    msg = ""
    while True:
        draw(stdscr, q, msg)
        k = wait_key(stdscr)
        if q.over:
            end_page(stdscr, q.over, q.items)
            return
        if k in (ord("q"), 27):
            draw(stdscr, q, " Leave? The quest is saved - press c on the title to continue.  y = leave")
            if wait_key(stdscr) in (ord("y"), ord("Y")):
                q.autosave()
                return
            msg = ""
            continue
        if k == ord("?"):
            page(stdscr, HELP)
            continue
        msg = apply_key(q, k)
        msg = " " + msg if msg else ""


# ------------------------------------------------------------------ play together
# Up to five decks share one quest over the encrypted team network (net.py).
# The host deck runs the whole game; each player controls their own
# volunteer and sends key presses; the host sends everyone the screen state.
# Volunteers nobody picked are played on the host deck.

class Link:
    """Talks to the other decks through the team hub. Tests swap in a fake."""

    def __init__(self, hub=None):
        self.hub = hub or net.HUB
        self.inbox = deque()

    @property
    def nick(self):
        return self.hub.nick

    def open(self, stdscr):
        if not net.ensure_started(stdscr):
            return False
        self.hub.game_listener = self.inbox.append
        return True

    def close(self):
        if getattr(self.hub, "game_listener", None) == self.inbox.append:
            self.hub.game_listener = None

    def send(self, kind, **data):
        return self.hub.send(kind, **data)

    def online(self):
        return self.hub.online()

    def poll(self):
        while self.inbox:
            yield self.inbox.popleft()


def together(stdscr, rng=None, link=None):
    link = link or Link()
    if not link.open(stdscr):
        return 0
    try:
        k = page(stdscr, ["PLAY TOGETHER", "",
                          "Up to five decks play one quest. Each person plays their own",
                          "volunteer. The host deck plays anyone nobody picked.", "",
                          "  h   host a game on this deck",
                          "  j   join a game another deck is hosting"]
                     + ([f"  c   continue this deck's saved team quest (floor {team['floor'] + 1}/3)"]
                        if (team := saved_game(TEAM_SAVE)) else []),
                     "h = host   j = join   c = continue   q = back" if team else "h = host   j = join   q = back")
        if k == ord("h"):
            return host(stdscr, link, rng)
        if k == ord("c") and team:
            return host(stdscr, link, rng, saved=team)
        if k == ord("j"):
            return join(stdscr, link)
        return 0
    finally:
        link.close()


def lobby_lines(seats, me, host_nick):
    out = []
    for i, v in enumerate(VOLUNTEERS):
        who = seats[i]
        tag = "you" if who == me else (who or f"open (played by {host_nick})")
        out.append(f"   {i + 1}  {v['ch']}  {v['name']:<10} {v['role']:<13} {tag}")
    return out


def host(stdscr, link, rng=None, saved=None):
    gid = uuid.uuid4().hex[:6]
    me = link.nick
    seats = list(saved["owners"]) if saved and saved.get("owners") else [None] * len(VOLUNTEERS)
    last = 0.0
    while True:
        for m in link.poll():
            if m.get("game") != gid:
                continue
            who = str(m.get("from", ""))[:20]
            if m.get("kind") == "od_claim":
                seat = m.get("seat")
                if isinstance(seat, int) and 0 <= seat < len(seats) and seats[seat] in (None, who):
                    seats = [None if s == who else s for s in seats]
                    seats[seat] = who
            elif m.get("kind") == "od_leave":
                seats = [None if s == who else s for s in seats]
        now = time.monotonic()
        if now - last > 1.0:
            link.send("od_lobby", game=gid, host=me, seats=seats)
            last = now
        stdscr.erase()
        common.put(stdscr, 0, 0, f" OVERDUE!  hosting a team game  (code {gid})".ljust(80),
                   curses.A_REVERSE | curses.A_BOLD)
        common.put(stdscr, 2, 3, "Other decks: open OVERDUE!, press p, then j to join this game.")
        common.put(stdscr, 3, 3, "Press 1-5 to play a volunteer on this deck (again to free it).")
        if saved:
            common.put(stdscr, 13, 3, f"Continuing the saved quest: floor {saved['floor'] + 1}/3, "
                       f"{saved['items']} items. Teammates get their volunteer back when they join.",
                       common.color(common.GREEN))
        for i, line in enumerate(lobby_lines(seats, me, me)):
            common.put(stdscr, 5 + i, 0, line, common.color(VOLUNTEERS[i]["color"]) | curses.A_BOLD)
        others = sorted({s for s in seats if s and s != me})
        common.put(stdscr, 11, 3, f"Players joined: {', '.join(others) if others else 'nobody yet'}")
        common.put(stdscr, 23, 0, " Enter = start the quest    1-5 = pick a volunteer    q = cancel", curses.A_DIM)
        stdscr.refresh()
        stdscr.timeout(150)
        net.check_alert(stdscr, 150)
        k = stdscr.getch()
        if k in (ord("q"), 27):
            link.send("od_end", game=gid)
            return 0
        if ord("1") <= k <= ord("5"):
            i = k - ord("1")
            seats[i] = me if seats[i] is None else None     # take it, or free it for someone else
        if k in (10, 13, curses.KEY_ENTER):
            q = Quest(rng, saved=saved, save_name=TEAM_SAVE)
            q.owners = seats
            return host_game(stdscr, link, q, gid)


def controller(q, link):
    """Nick of the deck that controls the current volunteer (None = the host)."""
    owner = q.owners[q.turn]
    if owner and owner != link.nick and owner in link.online():
        return owner
    return None


def snapshot(q, gid, acks, notes):
    grid = "".join(q.grid[y][x] if (x, y) in q.seen else " " for y in range(MAP_H) for x in range(MAP_W))
    vis = 0
    for x, y in q.visible:
        vis |= 1 << (y * MAP_W + x)
    return dict(game=gid, floor=q.floor, grid=grid, vis=format(vis, "x"),
                rakes=[[x, y] for x, y in q.rakes_seen & q.rakes],
                things=[[t["x"], t["y"], t["ch"]] for t in q.things if (t["x"], t["y"]) in q.visible],
                team=[[v["x"], v["y"], v["hp"], v["max"]] for v in q.team],
                owners=q.owners, turn=q.turn, steps=q.steps, dice=q.dice, acted=q.acted,
                items=q.items, tape=q.tape, zaps=q.zaps, kits=q.kits, log=q.log[-10:],
                over=q.over, acks=acks, notes=notes)


class View:
    """What a joining deck draws: the host's game state, rebuilt from a snapshot."""

    def __init__(self, st):
        self.floor, self.turn, self.steps = st["floor"], st["turn"], st["steps"]
        self.dice, self.acted, self.over = st["dice"], st["acted"], st["over"]
        self.items, self.tape, self.zaps, self.kits = st["items"], st["tape"], st["zaps"], st["kits"]
        self.log, self.owners = st["log"], st["owners"]
        g = st["grid"]
        self.grid = [list(g[y * MAP_W:(y + 1) * MAP_W]) for y in range(MAP_H)]
        self.seen = {(x, y) for y in range(MAP_H) for x in range(MAP_W) if self.grid[y][x] != " "}
        vis = int(st["vis"] or "0", 16)
        self.visible = {(i % MAP_W, i // MAP_W) for i in range(MAP_W * MAP_H) if vis >> i & 1}
        self.rakes = self.rakes_seen = {tuple(r) for r in st["rakes"]}
        self.things = [dict(x=x, y=y, ch=ch) for x, y, ch in st["things"]]
        self.team = [dict(v, x=x, y=y, hp=hp, max=mx) for v, (x, y, hp, mx) in zip(VOLUNTEERS, st["team"])]

    @property
    def hero(self):
        return self.team[self.turn]


def whose(q, me, host_nick):
    owner = q.owners[q.turn] if q.owners[q.turn] else host_nick
    return "YOUR TURN: " if owner == me else f"{owner}'s turn: "


def host_game(stdscr, link, q, gid):
    me = link.nick
    acks, notes = {}, {}
    msg, last, dirty, msg_at = "", 0.0, True, 0.0
    while True:
        if msg and time.monotonic() - msg_at > 4:
            msg = ""
        for m in link.poll():
            if m.get("game") != gid:
                continue
            who = str(m.get("from", ""))[:20]
            kind = m.get("kind")
            if kind == "od_key":
                seq = m.get("seq", 0)
                if not isinstance(seq, int) or seq <= acks.get(who, 0):
                    continue
                acks[who] = seq
                if not q.over and controller(q, link) == who and m.get("key") in GAME_KEYS:
                    notes[who] = [seq, apply_key(q, m["key"])]
                dirty = True
            elif kind == "od_leave":
                q.owners = [None if s == who else s for s in q.owners]
                q.say(f"{who} left; this deck plays their volunteer now.")
                dirty = True
            elif kind == "od_claim" and isinstance(m.get("seat"), int) and 0 <= m["seat"] < len(q.owners):
                if q.owners[m["seat"]] is None:            # late joiner takes a free volunteer
                    q.owners = [None if s == who else s for s in q.owners]
                    q.owners[m["seat"]] = who
                    q.say(f"{who} joins as {VOLUNTEERS[m['seat']]['name']}.")
                    dirty = True
        now = time.monotonic()
        if dirty or now - last > 1.0:
            link.send("od_state", **snapshot(q, gid, acks, notes))
            link.send("od_lobby", game=gid, host=me, seats=q.owners, started=True)
            last, dirty = now, False
        mine = controller(q, link) is None
        draw(stdscr, q, msg, "YOUR TURN: " if mine else f"{controller(q, link)}'s turn: ")
        if q.over:
            for _ in range(3):
                link.send("od_state", **snapshot(q, gid, acks, notes))
            end_page(stdscr, q.over, q.items)
            return q.items
        stdscr.timeout(120)
        net.check_alert(stdscr, 120)
        k = stdscr.getch()
        if k == -1:
            continue
        if k in (ord("q"), 27):
            draw(stdscr, q, " Stop for everyone? It's saved on this deck to continue later.  y = stop")
            if wait_key(stdscr) in (ord("y"), ord("Y")):
                q.autosave()
                link.send("od_end", game=gid)
                return 0
            continue
        if k == ord("?"):
            page(stdscr, HELP)
            continue
        msg_at = time.monotonic()
        if not mine:
            msg = f" It's {controller(q, link)}'s turn - watch their move."
            continue
        msg = apply_key(q, k)
        msg = " " + msg if msg else ""
        dirty = True


def join(stdscr, link):
    me = link.nick
    games = {}          # game id -> (host, seats, started, last seen)
    pick = 0
    while True:
        for m in link.poll():
            gid = m.get("game")
            if m.get("kind") == "od_lobby" and isinstance(m.get("seats"), list):
                games[gid] = (str(m.get("host", "?"))[:20], m["seats"], bool(m.get("started")), time.monotonic())
            elif m.get("kind") == "od_end":
                games.pop(gid, None)
            elif m.get("kind") == "od_state" and gid in games and me in (m.get("owners") or []):
                return join_game(stdscr, link, gid, games[gid][0], m)
        now = time.monotonic()
        games = {g: v for g, v in games.items() if now - v[3] < 5}
        ids = sorted(games)
        pick = min(pick, max(0, len(ids) - 1))
        stdscr.erase()
        common.put(stdscr, 0, 0, " OVERDUE!  join a team game".ljust(80), curses.A_REVERSE | curses.A_BOLD)
        if not ids:
            common.put(stdscr, 3, 3, "Looking for games... ask a teammate to host one (p, then h).")
        else:
            gid = ids[pick]
            host_nick, seats, started, _ = games[gid]
            more = f"   (Tab: next of {len(ids)} games)" if len(ids) > 1 else ""
            state = "already started - pick an open volunteer to jump in" if started else "waiting to start"
            common.put(stdscr, 2, 3, f"{host_nick}'s game, {state}{more}")
            for i, line in enumerate(lobby_lines(seats, me, host_nick)):
                common.put(stdscr, 4 + i, 0, line, common.color(VOLUNTEERS[i]["color"]) | curses.A_BOLD)
            if me in seats:
                common.put(stdscr, 10, 3, f"You're in! Waiting for {host_nick} to start the quest...",
                           common.color(common.GREEN) | curses.A_BOLD)
            else:
                common.put(stdscr, 10, 3, "Press 1-5 to pick your volunteer.")
        common.put(stdscr, 23, 0, " 1-5 = pick a volunteer    Tab = next game    q = back", curses.A_DIM)
        stdscr.refresh()
        stdscr.timeout(150)
        net.check_alert(stdscr, 150)
        k = stdscr.getch()
        if k in (ord("q"), 27):
            for gid, (_, seats, _, _) in games.items():
                if me in seats:
                    link.send("od_leave", game=gid)
            return 0
        if k == 9 and ids:
            pick = (pick + 1) % len(ids)
        if ids and ord("1") <= k <= ord("5"):
            gid = ids[pick]
            link.send("od_claim", game=gid, seat=k - ord("1"))


def join_game(stdscr, link, gid, host_nick, first):
    me = link.nick
    view, seq, pending, sent_at = View(first), 0, None, 0.0
    last_state, msg, shown, msg_at = time.monotonic(), "", 0, 0.0
    while True:
        if msg and time.monotonic() - msg_at > 4:
            msg = ""
        for m in link.poll():
            if m.get("game") != gid:
                continue
            if m.get("kind") == "od_end":
                common.notice(stdscr, f"{host_nick} ended the quest.")
                return view.items
            if m.get("kind") == "od_state":
                try:
                    view = View(m)
                except (KeyError, TypeError, ValueError):
                    continue
                last_state = time.monotonic()
                if pending is not None and (m.get("acks") or {}).get(me, 0) >= pending[1]:
                    pending = None
                note = (m.get("notes") or {}).get(me)
                if note and note[0] > shown:
                    shown = note[0]
                    msg, msg_at = (" " + note[1] if note[1] else ""), time.monotonic()
        now = time.monotonic()
        if pending is not None and now - sent_at > 0.5:      # lost packet: send it again
            link.send("od_key", game=gid, key=pending[0], seq=pending[1])
            sent_at = now
        if now - last_state > 15:
            common.notice(stdscr, f"Lost contact with {host_nick}'s deck.")
            return view.items
        if view.over:
            end_page(stdscr, view.over, view.items)
            return view.items
        draw(stdscr, view, msg, whose(view, me, host_nick))
        stdscr.timeout(120)
        net.check_alert(stdscr, 120)
        k = stdscr.getch()
        if k == -1:
            continue
        if k in (ord("q"), 27):
            draw(stdscr, view, " Leave the quest? The host takes over your volunteer.  y = leave")
            if wait_key(stdscr) in (ord("y"), ord("Y")):
                link.send("od_leave", game=gid)
                return view.items
            continue
        if k == ord("?"):
            page(stdscr, HELP)
            continue
        owner = view.owners[view.turn]
        if owner != me:
            msg, msg_at = f" It's {owner or host_nick}'s turn - watch their move.", now
            continue
        if k in GAME_KEYS and pending is None:
            seq += 1
            pending = (k, seq)
            sent_at = now
            msg = ""
            link.send("od_key", game=gid, key=k, seq=seq)

"""BRICKFALL: an Atari-style brick-breaker for the terminal."""
import curses
import random
import time

import common
import net

FPS = 30
BRICK_W = 6
BRICK_ROWS = 5
TOP = 3
ROW_COLORS = [common.RED, common.MAGENTA, common.YELLOW, common.GREEN, common.CYAN]


def new_wall(w):
    cols = max(1, (w - 2) // BRICK_W)
    offset = (w - cols * BRICK_W) // 2
    return {(r, c) for r in range(BRICK_ROWS) for c in range(cols)}, offset


def run(stdscr):
    curses.curs_set(0)
    stdscr.timeout(0)
    high = common.load_json("arcade.json", {}).get("high", 0)

    def reset_game():
        return {"score": 0, "lives": 3, "level": 1, "speed": 1.0}

    g = reset_game()
    h, w = stdscr.getmaxyx()
    bricks, offset = new_wall(w)
    pw = max(7, w // 8)
    px = (w - pw) / 2
    x = y = vx = vy = 0.0
    stuck, paused, over = True, False, False

    while True:
        start = time.monotonic()
        h, w = stdscr.getmaxyx()
        if w < 40 or h < 15:
            stdscr.erase()
            common.put(stdscr, 0, 0, "Make the window at least 40x15 (q to quit)")
            stdscr.refresh()
            if stdscr.getch() in (ord("q"), 27):
                return
            time.sleep(0.2)
            continue

        if net.check_alert(stdscr, 0):
            paused = not over   # pause the game while you read the alert

        # --- input: drain every key pressed since the last frame
        while True:
            key = stdscr.getch()
            if key == -1:
                break
            if key in (ord("q"), 27):
                if g["score"] > high:
                    common.save_json("arcade.json", {"high": g["score"]})
                stdscr.timeout(-1)
                return
            if over:
                if key == ord(" "):
                    g = reset_game()
                    bricks, offset = new_wall(w)
                    stuck, over = True, False
                continue
            if key in (curses.KEY_LEFT, ord("a")):
                px -= 3
            elif key in (curses.KEY_RIGHT, ord("d")):
                px += 3
            elif key == ord("p"):
                paused = not paused
            elif key == ord(" ") and stuck:
                stuck = False
                vx = random.choice((-0.45, 0.45)) * g["speed"]
                vy = -0.35 * g["speed"]

        px = max(1.0, min(px, w - 1 - pw))
        paddle_y = h - 2

        # --- physics (two half-steps so the ball cannot skip a brick)
        if stuck:
            x, y = px + pw / 2, paddle_y - 1.0
        elif not paused and not over:
            for _ in range(2):
                x += vx / 2
                y += vy / 2
                if x < 1:
                    x, vx = 1.0, abs(vx)
                elif x > w - 2:
                    x, vx = float(w - 2), -abs(vx)
                if y < 1:
                    y, vy = 1.0, abs(vy)
                row = int(y) - TOP
                if 0 <= row < BRICK_ROWS and x >= offset:
                    cell = (row, int((x - offset) // BRICK_W))
                    if cell in bricks:
                        bricks.discard(cell)
                        vy = -vy
                        g["score"] += 10 * (BRICK_ROWS - row)
                if vy > 0 and int(y) >= paddle_y - 1 and px - 0.5 <= x <= px + pw + 0.5:
                    y = paddle_y - 1.0
                    vy = -abs(vy)
                    hit = (x - (px + pw / 2)) / (pw / 2)  # -1 left edge .. +1 right edge
                    vx = 0.7 * g["speed"] * hit
                    if abs(vx) < 0.15:
                        vx = 0.15 if vx >= 0 else -0.15
                if y >= h - 1:
                    g["lives"] -= 1
                    stuck = True
                    if g["lives"] <= 0:
                        over = True
                        if g["score"] > high:
                            high = g["score"]
                            common.save_json("arcade.json", {"high": high})
                    break
            if not bricks:
                g["level"] += 1
                g["speed"] *= 1.12
                bricks, offset = new_wall(w)
                stuck = True

        # --- draw
        stdscr.erase()
        hud = (f" BRICKFALL   score {g['score']}   lives {'*' * max(0, g['lives'])}"
               f"   level {g['level']}   best {max(high, g['score'])}")
        common.put(stdscr, 0, 0, hud.ljust(w - 1), curses.A_REVERSE | curses.A_BOLD)
        for (r, c) in bricks:
            attr = common.color(ROW_COLORS[r % len(ROW_COLORS)]) | curses.A_REVERSE
            common.put(stdscr, TOP + r, offset + c * BRICK_W, " " * (BRICK_W - 1), attr)
        common.put(stdscr, paddle_y, int(px), " " * pw, curses.A_REVERSE | curses.A_BOLD)
        common.put(stdscr, int(y), int(x), "O", curses.A_BOLD | common.color(common.WHITE))
        if over:
            common.center(stdscr, h // 2, f" GAME OVER  score {g['score']} ",
                          curses.A_REVERSE | curses.A_BOLD)
            common.center(stdscr, h // 2 + 2, "Space play again   q quit")
        elif paused:
            common.center(stdscr, h // 2, " PAUSED (p) ", curses.A_REVERSE)
        elif stuck:
            common.center(stdscr, h // 2, "Left/Right or A/D move   Space launch   p pause   q quit")
        stdscr.refresh()

        time.sleep(max(0.0, 1 / FPS - (time.monotonic() - start)))

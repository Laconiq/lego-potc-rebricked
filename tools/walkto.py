"""Walks the player through waypoints: walkto.py x z [x z ...] (GAME=<game folder> as for game.py).

The stick is camera-relative and the camera turns, so each short press is followed by a measure of the motion, and the
stick angle is corrected by the error. Against an obstacle it tries aside, alternately left and right; it stops with
exit code 1 when the player still does not move (a wall, a step).
"""
import sys, math, re
sys.path.insert(0, __import__('os').path.dirname(__file__))
import guard; guard.limit()
import game
def pos():
    s = game.ask('state'); m = re.search(r'level=(\S+).*x=(-?[\d.]+) y=(-?[\d.]+) z=(-?[\d.]+)', s)
    return m.group(1), float(m.group(2)), float(m.group(3)), float(m.group(4))
pts = list(map(float, sys.argv[1:])); off = 0.0  # stick angle minus world angle
for tx, tz in zip(pts[::2], pts[1::2]):
    stuck = 0
    for step in range(80):
        lv, x, y, z = pos()
        d = math.hypot(tx - x, tz - z)
        if d < 0.12: break
        want = math.atan2(tz - z, tx - x); a = want + off
        game.pad(0, math.cos(a), math.sin(a), 14)
        lv2, x2, y2, z2 = pos(); mv = math.hypot(x2 - x, z2 - z)
        if mv > 0.01:
            got = math.atan2(z2 - z, x2 - x); e = (want - got + math.pi) % (2 * math.pi) - math.pi
            off += 0.6 * e; stuck = 0
        else:  # against something: try aside, alternately left and right, wider each time
            stuck += 1
            side = (1 if stuck % 2 else -1) * (0.6 + 0.3 * (stuck // 2))
            game.pad(0, math.cos(a + side), math.sin(a + side), 10)
            if stuck > 8: print(f'stuck at {x2:.2f} {y2:.2f} {z2:.2f} on the way to {tx} {tz}'); sys.exit(1)
    print(f'{lv2} {x2:.2f} {y2:.2f} {z2:.2f}')

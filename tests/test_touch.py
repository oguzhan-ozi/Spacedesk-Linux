"""Self-checks for touch -> mouse. Run: python3 tests/test_touch.py"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from touch import DOWN, LEFT, MOVE, RIGHT, UP, TouchMouse


class Out(list):
    def move(self, x, y): self.append(("move", round(x), round(y)))
    def button(self, c, p): self.append((c, p))
    def scroll(self, x, y): self.append(("scroll", round(x), round(y)))


def run(*events, flip=False, wait=0):
    o = Out(); m = TouchMouse(o, 1920, 1080, flip)
    for e in events:
        if isinstance(e, float): time.sleep(e)
        else: m.event(*e, 2560, 1600)
    return o, m


click = [(LEFT, True), (LEFT, False)]
# 1920x1080 in 2560x1600: scale 4/3, bars of 80 px above and below
assert run((DOWN, 0, 1280, 800), (UP, 0, 1280, 800))[0] == [("move", 960, 540)] + click
assert run((DOWN, 0, 0, 10), (UP, 0, 0, 10))[0][0] == ("move", 0, 0)                  # on the black bar
assert run((DOWN, 0, 2559, 1599))[0][0] == ("move", 1919, 1079)
assert run((DOWN, 0, 0, 80), flip=True)[0][0] == ("move", 1919, 1079)
o, _ = run((DOWN, 0, 1280, 800), (MOVE, 0, 1284, 800), (MOVE, 0, 1600, 800), (UP, 0, 1600, 800))
assert o == [("move", 960, 540), (LEFT, True), ("move", 1200, 540), (LEFT, False)]
o, _ = run((DOWN, 0, 1280, 800), 0.8, (UP, 0, 1280, 800))                            # hold: right click, no left click
assert o == [("move", 960, 540), (RIGHT, True), (RIGHT, False)]
o, _ = run((DOWN, 0, 1000, 800), (DOWN, 1, 1200, 800), (MOVE, 0, 1000, 880), (MOVE, 1, 1200, 880),
           (UP, 0, 1000, 880), (UP, 1, 1200, 880))
assert o == [("move", 750, 540), ("scroll", 0, 30), ("scroll", 0, 30)]
o, _ = run((DOWN, 0, 1280, 800), (UP, 0, 1280, 800), (DOWN, 0, 1300, 810), (UP, 0, 1300, 810))
assert o == ([("move", 960, 540)] + click) * 2                                        # double tap on one spot
o, m = run((DOWN, 0, 1280, 800), (MOVE, 0, 1600, 800)); m.reset()
assert o[-1] == (LEFT, False)                                                         # viewer lost while dragging
print("ok")

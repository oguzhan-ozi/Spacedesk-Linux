"""Fingers on the viewer -> mouse on the virtual monitor.

KDE's portal accepts touch events but ignores which monitor they belong to, so they would land on another screen;
absolute mouse positions are placed correctly. Tap = click, drag = drag, hold = right click, two fingers = scroll."""
import math, threading, time

MOVE, DOWN, UP = 1, 3, 5                       # VERIFIED against a real viewer's log
LEFT, RIGHT = 0x110, 0x111                     # evdev BTN_LEFT, BTN_RIGHT
SLOP, HOLD_S, DOUBLE_S = 0.012, 0.6, 0.45      # GUESS: part of the picture width, seconds, seconds


class TouchMouse:
    """out: object with move(x, y), button(code, pressed) and scroll(dx, dy), all in monitor pixels."""

    def __init__(self, out, width, height, flip=False):
        self.out, self.w, self.h, self.flip = out, width, height, flip
        self.lock, self.fingers, self.mode, self.timer = threading.Lock(), {}, None, None
        self.start = self.pos = (0, 0)
        self.last_tap, self.last_pos = 0.0, (0, 0)

    def place(self, x, y, rx, ry):
        """Picture position -> monitor position; the picture has black bars when the shapes differ."""
        k = min(rx / self.w, ry / self.h)
        x, y = (x - (rx - self.w * k) / 2) / k, (y - (ry - self.h * k) / 2) / k
        if self.flip:
            x, y = self.w - x, self.h - y
        return min(max(x, 0), self.w - 1), min(max(y, 0), self.h - 1)

    def event(self, action, finger, x, y, rx, ry):
        if rx <= 0 or ry <= 0:
            return
        p = self.place(x, y, rx, ry)
        with self.lock:
            if action == DOWN:
                self.fingers[finger] = p
                if len(self.fingers) == 1:
                    if time.monotonic() - self.last_tap < DOUBLE_S and math.dist(p, self.last_pos) < self.w * SLOP * 3:
                        p = self.last_pos  # a double tap never hits exactly the same spot
                    self.mode, self.start, self.pos = "wait", p, p
                    self.out.move(*p)
                    self.timer = threading.Timer(HOLD_S, self.hold, (p,))
                    self.timer.daemon = True
                    self.timer.start()
                elif self.mode == "wait":
                    self.timer.cancel()
                    self.mode, self.pos = "scroll", self.middle()
            elif action == MOVE and finger in self.fingers:
                self.fingers[finger] = p
                if self.mode == "wait" and math.dist(p, self.start) > self.w * SLOP:
                    self.timer.cancel()
                    self.mode = "drag"
                    self.out.button(LEFT, True)
                if self.mode == "drag" and len(self.fingers) == 1:
                    self.pos = p
                    self.out.move(*p)
                elif self.mode == "scroll" and len(self.fingers) > 1:
                    m = self.middle()
                    self.out.scroll(m[0] - self.pos[0], m[1] - self.pos[1])
                    self.pos = m
            elif action == UP and finger in self.fingers:
                del self.fingers[finger]
                if not self.fingers:
                    self.finish(tap=True)

    def middle(self):
        n = len(self.fingers)
        return sum(p[0] for p in self.fingers.values()) / n, sum(p[1] for p in self.fingers.values()) / n

    def hold(self, p):
        with self.lock:
            if self.mode == "wait" and self.start is p:
                self.mode = "held"
                self.out.button(RIGHT, True)
                self.out.button(RIGHT, False)

    def finish(self, tap=False):
        if self.timer:
            self.timer.cancel()
        if self.mode == "drag":
            self.out.button(LEFT, False)
        elif self.mode == "wait" and tap:
            self.out.button(LEFT, True)
            self.out.button(LEFT, False)
            self.last_tap, self.last_pos = time.monotonic(), self.start
        self.mode = None

    def reset(self):
        """The viewer left: never keep a button pressed."""
        with self.lock:
            self.fingers.clear()
            self.finish()

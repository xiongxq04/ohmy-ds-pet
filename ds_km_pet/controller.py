"""Monotonic millisecond clock. No physical key identifiers or event history."""
from dataclasses import dataclass
from math import exp, hypot, sin, tau
from random import randint


@dataclass(frozen=True)
class Expression:
    tilt: float = 0
    lift: float = 0
    lids: str = "open"
    smile: bool = False
    fast: bool = False
    typing: str = "rest"


class Motion:
    def __init__(self, now=0, random_delay=randint):
        self.last = self.pending = self.last_input = None
        self.started = [None, None]
        self.side = 0
        self.x = self.y = self.tilt = 0.0
        self.counts = [0] * 20
        self.bucket = now // 50
        self.fast = self.asleep = self.near = False
        self.entered = self.cursor = None
        self.cooldown = self.smile_until = self.blink_until = now
        self.epoch = self.activity = self.moved = now
        self.delay = random_delay
        self.blink_at = now + self.delay(3000, 6000)

    def _advance(self, now):
        bucket = now // 50
        for i in range(self.bucket + 1, min(bucket, self.bucket + 20) + 1):
            self.counts[i % 20] = 0
        self.bucket = bucket
        if sum(self.counts) <= 4:
            self.fast = False

    def wake(self, now):
        self.activity = now
        if self.asleep:
            self.asleep = False
            self.blink_until = now
            self.blink_at = now + self.delay(3000, 6000)

    def click(self, now):
        self.wake(now)
        self.smile_until = now + 600

    def beat(self, now):
        self.wake(now)
        self._advance(now)
        self.counts[self.bucket % 20] += 1
        self.fast |= sum(self.counts) >= 7
        self.last_input = self.pending = now
        self.tick(now)

    def tick(self, now):
        self._advance(now)
        if self.pending is None:
            return
        if now - self.pending > 50:
            self.pending = None
        elif self.last is None or now - self.last >= 80:
            self.last = self.started[self.side] = now
            self.side ^= 1
            self.pending = None

    def pose(self, now):
        self.tick(now)

        def depth(start):
            if start is None:
                return 0.0
            t = now - start
            return max(0.0, min((t + 5) / 50, (130 - t) / 85))

        return tuple(depth(start) for start in self.started)

    def look(self, dx, dy, width, dt):
        u, v = dx / (1.5 * width), dy / width
        length = max(1, hypot(u, v))
        f = 1 - exp(-dt / 55)
        self.x += (u / length - self.x) * f
        self.y += (v / length - self.y) * f
        return self.x, self.y

    def blink(self, now):
        if now >= self.blink_until:
            self.blink_until = now + 140
        self.blink_at = now + self.delay(3000, 6000)

    def pointer(self, now, position, dx, dy, width, dt):
        x, y = position
        if self.cursor is None:
            self.cursor = position
        elif hypot(x - self.cursor[0], y - self.cursor[1]) >= 3:
            self.moved = now
            self.cursor = position
            self.wake(now)
        distance = hypot(dx, dy) / width
        if distance < .55:
            if self.entered is None:
                self.entered = now
            if not self.near and now - self.entered >= 250 and now >= self.cooldown:
                self.near = True
                self.cooldown = now + 3000
                self.blink(now)
        else:
            self.entered = None
            if distance > .75:
                self.near = False
        if not self.near and now - self.moved >= 1500:
            dx = dy = 0
        return self.look(dx, dy, width, dt)

    def expression(self, now, dt, enabled):
        self.asleep = enabled and now - self.activity >= 60000
        if now >= self.blink_at and not self.asleep:
            self.blink(now)
        remaining = self.blink_until - now
        lids = "closed" if self.asleep or 35 < remaining <= 105 else "half" if remaining > 0 else "open"
        elapsed = now - self.last_input if self.last_input is not None else 1200
        typing = "type" if elapsed < 450 else "hover" if elapsed < 1200 else "rest"
        limit = 2.5 if typing == "type" else 5
        target = 0 if self.asleep else self.x * limit
        self.tilt += (target - self.tilt) * (1 - exp(-dt / 160))
        self.tilt = max(-limit, min(limit, self.tilt))
        lift = sin(tau * (now - self.epoch) / 3500)
        if self.asleep:
            lift -= 4
        elif self.near:
            lift += 2
        if self.fast:
            lift -= 1.5
        return Expression(round(self.tilt, 2), round(lift, 1), lids, now < self.smile_until, self.fast, typing)

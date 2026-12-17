"""Monotonic millisecond clock. No physical key identifiers or event history."""
from dataclasses import dataclass
from math import exp, hypot, sin, tau, pi
from random import randint


@dataclass(frozen=True)
class Expression:
    tilt: float = 0
    lift: float = 0
    lids: str = "open"
    smile: bool = False
    fast: bool = False
    typing: str = "rest"
    mood: str = "idle"
    mouse: int = 0
    accessory: bool = False
    zones: tuple[int, int] = (1, 4)
    grip: float = 0
    fin: float = 0
    lean: float = 0
    wheel: float = 0


class Motion:
    def __init__(self, now=0, random_delay=randint):
        self.last = self.pending = self.last_input = None
        self.started = [None, None]
        self.zones = [1, 4]
        self.pending_zone = None
        self.grip = 0.
        self.tracking_since = self.wheel_at = None
        self.wheel_dir = 0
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
        self.reaction = "idle"
        self.until = self.mouse_until = self.surge_until = now
        self.button = self.streak = 0

    def react(self, now, mood, duration=1400):
        self.wake(now)
        self.reaction, self.until = mood, now + duration

    def mouse(self, now, button):
        self.wake(now)
        if button in (3, 4):
            self.wheel_at, self.wheel_dir = now, 1 if button == 3 else -1
            return
        self.button, self.mouse_until = button, now + 185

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

    def beat(self, now, zone=None):
        self.wake(now)
        if self.last_input is None or now - self.last_input > 650:
            self.streak = 0
        self.streak += 1
        if self.streak == 42:
            self.surge_until = now + 2400
        self._advance(now)
        self.counts[self.bucket % 20] += 1
        self.fast |= sum(self.counts) >= 7
        self.last_input = self.pending = now
        self.pending_zone = zone
        self.tick(now)

    def tick(self, now):
        self._advance(now)
        if self.pending is None:
            return
        if now - self.pending > 50:
            self.pending = self.pending_zone = None
        elif self.last is None or now - self.last >= 80:
            zone = self.pending_zone
            side = self.side if zone is None else int(zone >= 3)
            self.zones[side] = zone if zone is not None else (1, 4)[side]
            self.last = self.started[side] = now
            self.side = side ^ 1
            self.pending = self.pending_zone = None

    def pose(self, now):
        self.tick(now)

        def depth(start):
            if start is None:
                return 0.0
            t = now - start
            return max(0.0, min((t + 5) / 50, (130 - t) / 85))

        for side, start in enumerate(self.started):
            if start is not None and now - start >= 130:
                self.zones[side] = (1, 4)[side]
        return tuple(depth(start) for start in self.started)

    def look(self, dx, dy, width, dt):
        u, v = dx / (.43 * width), dy / (.38 * width)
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
        distance = hypot(dx, dy) / width
        # Outside the existing near-zone release radius, only ease back to rest.
        # Never retain distant positions or let them wake the pet.
        if distance > .75:
            self.cursor = self.entered = None
            self.tracking_since = None
            self.near = False
            return self.look(0, 0, width, dt)
        x, y = position
        if self.cursor is None or hypot(x - self.cursor[0], y - self.cursor[1]) >= 3:
            if self.cursor is None or now - self.moved > 260:
                self.tracking_since = now
            self.moved = now
            self.cursor = position
            self.wake(now)
        if distance < .55:
            if self.entered is None:
                self.entered = now
            if not self.near and now - self.entered >= 250 and now >= self.cooldown:
                self.near = True
                self.cooldown = now + 3000
                self.blink(now)
        else:
            self.entered = None
        if not self.near and now - self.moved >= 1500:
            dx = dy = 0
        return self.look(dx, dy, width, dt)

    def expression(self, now, dt, enabled, whale=False, quiet=False):
        self.asleep = enabled and now - self.activity >= 60000
        if now >= self.blink_at and not self.asleep:
            self.blink(now)
        remaining = self.blink_until - now
        lids = "closed" if self.asleep or 35 < remaining <= 105 else "half" if remaining > 0 else "open"
        elapsed = now - self.last_input if self.last_input is not None else 1200
        typing = "type" if elapsed < 450 else "hover" if elapsed < 1200 else "rest"
        limit = 2.5 if typing == "type" else 4.5
        target = 0 if self.asleep else self.x * limit
        self.tilt += (target - self.tilt) * (1 - exp(-dt / 160))
        self.tilt = max(-limit, min(limit, self.tilt))
        lift = sin(tau * (now - self.epoch) / 3500)
        if self.asleep:
            lift -= 4
        elif self.near:
            lift += 4
        elif self.entered is not None:
            lift += 2
        if self.fast:
            lift -= 1.5
        if self.asleep:
            mood = "sleep"
        elif now < self.until:
            mood = self.reaction
        elif now < self.surge_until:
            mood = "cool"
        elif typing == "type":
            mood = "focus"
        elif now < self.smile_until:
            mood = "happy"
        else:
            mood = "idle"
        if mood in ("happy", "pet"):
            lids = "closed"
        wheel = fin = lean = 0.
        if whale:
            if self.wheel_at is not None and now - self.wheel_at < 230:
                wheel = self.wheel_dir * sin(pi * (now - self.wheel_at) / 230)
            # A passing pointer only attracts the eyes. Sustained nearby motion
            # initiates a reach; a keystroke takes priority over the mouse.
            moving = (self.tracking_since is not None and self.moved - self.tracking_since >= 75
                      and now - self.moved < 400)
            holding = elapsed >= 180 and (moving or now < self.mouse_until or wheel)
            speed = 56 if holding else 22 if elapsed < 180 else 105
            self.grip += (float(bool(holding)) - self.grip) * (1 - exp(-dt / speed))
            if not quiet and not self.asleep:
                if elapsed < 450:
                    lean = min(1., (now - self.epoch) / 100, (450-elapsed) / 200)
                    fin = (10 if self.fast else 4) * sin((now-self.epoch)*tau/390) * lean
                elif elapsed < 1000:
                    lean = -.75 * sin(pi * (elapsed-450)/550)
                lift -= 3 * lean
        if whale and not lean and not quiet:
            # Keep subpixel breathing, avoid repainting indistinguishable phases.
            lift = round(lift*5)/5
        if quiet:
            lift = 0
        return Expression(0 if quiet else round(self.tilt, 2), round(lift, 1), lids,
                          now < self.smile_until or mood in ("happy", "pet", "wink", "stars"),
                          self.fast, typing, mood, self.button if now < self.mouse_until else 0,
                          zones=tuple(self.zones), grip=round(self.grip, 2), fin=round(fin, 1),
                          lean=round(lean, 2), wheel=round(wheel, 2))

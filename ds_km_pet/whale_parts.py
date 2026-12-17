"""Layered whale sprites. The atlas and attachment points use 1254px art space."""
from math import atan2, degrees, hypot, radians, sin, cos

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor

from .rig import decode, local_file


GROUPS = {"torso": ("back", "dress"),
          "arms": ("sleeve", "cuff", "left", "right"),
          "hands": ("typing", "release", "grasp"),
          "desk": ("mat", "case", "mouse", "tail")}

# Largest projected width at 160% pet size and 150% display scale,
# with margin for the fully extended arm. Preserve original atlas files.
CACHE_WIDTH = {"back": 560, "dress": 350, "sleeve": 185, "cuff": 100,
               "left": 85, "right": 85, "typing": 80, "release": 80,
               "grasp": 80, "mat": 510, "case": 310, "mouse": 82, "tail": 215}


def read_parts(folder, data):
    return WhaleParts(read_sprites(folder, data, GROUPS))


def read_sprites(folder, data, groups):
    if data.get("canvas") != [1254, 1254]:
        raise ValueError("分层图集画布错误")
    sprites = {}
    for name, keys in groups.items():
        _, atlas = decode(local_file(folder, name + ".png"))
        size = (1024, 1536) if name == "hands" else (1254, 1254)
        if (atlas.width(), atlas.height()) != size:
            raise ValueError("分层图集尺寸错误")
        used = []
        for key in keys:
            box = data[name][key]
            if not isinstance(box, list) or len(box) != 4 or any(type(v) is not int for v in box):
                raise ValueError("分层图集坐标错误")
            rect = QRect(*box)
            if (rect.isEmpty() or not atlas.rect().contains(rect)
                    or any(rect.intersects(other) for other in used)):
                raise ValueError("分层图集范围错误")
            used.append(rect)
            sprite = atlas.copy(rect)
            if sprite.width() > CACHE_WIDTH[key]:
                sprite = sprite.scaledToWidth(CACHE_WIDTH[key], Qt.SmoothTransformation)
            sprites[key] = sprite
    return sprites


class WhaleParts:
    def __init__(self, sprites):
        self.sprites = sprites

    def draw(self, p, key, x, y, w, h):
        p.drawImage(QRectF(x, y, w, h), self.sprites[key])

    def body(self, p, face, dx, dy, turn):
        p.save()
        p.translate(1080, 970)
        p.rotate(face.fin + face.lift * .55)
        self.draw(p, "tail", -207, -272, 366, 427)
        p.restore()

        # The top of the curtain is concealed under the crown. Hold its hem
        # near the desk while the two face-framing locks swing independently.
        p.save()
        p.translate(606 + dx + 202*sin(radians(turn)), 612 + dy)
        p.rotate(.32*turn + face.sway*.45)
        self.draw(p, "back", -560, -52, 1120, 601 - dy*.7)
        p.restore()
        self.draw(p, "dress", 257, 773 + dy*.15, 697, 411)
        for side, key in enumerate(("left", "right")):
            root = 872 if side else 339
            p.save()
            p.translate(606+dx, 814+dy)
            p.rotate(turn)
            p.translate(root-606, -185)
            p.rotate(face.sway - turn*.42)
            self.draw(p, key, -52 if side else -101, -16, 155, 301)
            p.restore()

        self.draw(p, "mat", 116, 1130, 1018, 125)
        self.draw(p, "case", 282, 1093, 609, 145)

    def mouse(self, p, mx, my):
        p.setBrush(QColor(25, 43, 123, 66))
        p.drawEllipse(QPointF(963+mx, 1204+my), 71, 20)
        self.draw(p, "mouse", 888+mx, 1114+my, 150, 113)

    def sleeve(self, p, length):
        self.draw(p, "sleeve", -50, -59, length+93, 118)

    def arm(self, p, side, depth, x, y, angle, grip):
        # x,y is the palm center. Keep the cuff attached to the back of the
        # hand and aim the fabric from the elbow to that moving wrist.
        sign = 1 if side else -1
        theta = radians(angle)
        wx = x + sign*24*cos(theta) + 40*sin(theta)
        wy = y + sign*24*sin(theta) - 40*cos(theta)
        ex = (823 if side else 388) + .12*(wx-(780 if side else 426))
        ey = 994 + (wy-1054)*.15
        p.setBrush(QColor(12, 31, 81, round(42+38*depth)))
        p.drawEllipse(QPointF(x, y+38), 58, 12)
        p.save()
        p.translate(ex, ey)
        p.rotate(degrees(atan2(wy-ey, wx-ex)))
        self.sleeve(p, hypot(wy-ey, wx-ex))
        p.restore()
        p.save()
        p.translate(x, y)
        p.rotate(angle)
        p.scale(sign, 1)
        self.draw(p, "cuff", -56, -79, 173, 98)
        if side and grip > .78:
            self.draw(p, "grasp", -69, -48, 138, 106)
        elif side and grip > .25:
            self.draw(p, "release", -69, -47, 138, 97)
        else:
            self.draw(p, "typing", -68, -45, 136, 87)
        p.restore()

"""Desk characters with per-pack portrait contours, eye anchors and colors."""
from math import radians, sin
import re

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QLinearGradient, QPainterPath, QPen

from .keycaps import Palette, keybed, layout
from .rig import pair, read_json
from .whale import Whale, Layer, paths_from_data, path
from .whale_parts import WhaleParts, read_sprites


GROUPS = {"core": ("back", "dress"),
          "kit": ("mat", "case", "sleeve", "cuff", "mouse", "left", "right"),
          "hands": ("typing", "release", "grasp")}


class Costume(WhaleParts):
    def __init__(self, sprites, data):
        super().__init__(sprites)
        self.origin = pair(data["dress_origin"], (360, 790))
        self.extent = pair(data["dress_size"], (800, 520))
        self.lock_size = pair(data["lock_size"], (245, 450))
        self.case_size = pair(data["case_size"], (740, 200))

    def body(self, p, face, dx, dy, turn):
        p.save()
        p.translate(620+dx+220*sin(radians(turn)), 594+dy)
        p.rotate(.32*turn + face.sway*.45)
        self.draw(p, "back", -605, -35, 1210, 624-dy*.7)
        p.restore()
        x,y = self.origin
        self.draw(p, "dress", x,y+dy*.14,*self.extent)
        w,h = self.lock_size
        for x,key in ((333,"left"),(893,"right")):
            p.save()
            p.translate(606+dx, 814+dy)
            p.rotate(turn)
            p.translate(x-606, -193)
            p.rotate(face.sway-turn*.42)
            self.draw(p, key, -w*.5, -34, w, h)
            p.restore()
        self.draw(p, "mat", 78, 1132, 1092, 120)
        w,h = self.case_size
        self.draw(p, "case", 588-w*.5, 1235-h, w,h)

    def sleeve(self, p, length):
        # Hide the open end inside the elbow even when reaching for the mouse.
        edge = QPainterPath()
        edge.addRoundedRect(QRectF(-41,-55,length+76,110),46,46)
        p.setClipPath(edge, Qt.IntersectClip)
        self.draw(p,"sleeve",-55,-59,length+104,118)


class Portrait(Whale):
    """Use the desk motion and input model without any whale-specific head art."""
    articulated = True

    def __init__(self, folder, source, data):
        if data["canvas"] != list(self.size) or source is None:
            raise ValueError("角色画布错误")
        colors = data["palette"]
        if (not isinstance(colors, dict) or set(colors) != set(Palette.__annotations__)
                or any(not re.fullmatch("#[0-9a-fA-F]{6}", c) for c in colors.values())):
            raise ValueError("键盘配色错误")
        self.palette = Palette(**colors)
        keyboard = layout(read_json(folder,"keyboard.json"))
        self.caps = keyboard[0]
        self.board = keybed(*keyboard, palette=self.palette)
        sprites = read_sprites(folder, read_json(folder, "parts.json"), GROUPS)
        self.parts = Costume(sprites, data)
        self.head = Layer(source, paths_from_data(data, ("face",))[0])
        self.center = pair(data["center"], self.size)
        self.eyelids = paths_from_data(data, ("left_lid", "right_lid"))
        self.eyes = []
        for key in ("left_eye","right_eye"):
            x,y = pair(data[key], (1050, 820))
            if x < 200 or y < 300:
                raise ValueError("眼部锚点错误")
            self.eyes.append((x,y,source.copy(int(x)-64,int(y)-73,128,146)))

    def paint_head(self, p, part, mobile, gaze, face):
        part(self.head)
        for index,(x,y,iris) in enumerate(self.eyes):
            p.save()
            if face.lids != "open" or (index == 0 and face.mood == "wink"):
                skin = QLinearGradient(0,y-91,0,y+74)
                skin.setColorAt(0,QColor("#fff3eb"))
                skin.setColorAt(.68,QColor("#ffefe8"))
                skin.setColorAt(1,QColor("#ffe7df"))
                p.fillPath(self.eyelids[index],skin)
                p.translate(x,y)
                if index:
                    p.scale(-1,1)
                line = QPainterPath()
                line.moveTo(-91,12)
                arc = 51 if face.mood == "sleep" else -5 if face.lids=="half" else -41
                line.quadTo(-18,arc,54,12)
                p.setPen(QPen(QColor(self.palette.ink),10,Qt.SolidLine,Qt.RoundCap))
                p.setBrush(Qt.NoBrush)
                p.drawPath(line)
            elif abs(gaze[0])+abs(gaze[1]) > .03:
                # Only the inner eye may change, preserving the drawn lashes.
                p.translate(x,y)
                if index:
                    p.scale(-1,1)
                eye = path(-84,6,(-80,-78,26,-99,54,-26),
                           (78,31,36,72,-3,67),(-55,65,-78,47,-84,6))
                p.setClipPath(eye)
                fill = QLinearGradient(0,-68,0,27)
                fill.setColorAt(0,QColor("#cabfd7"))
                fill.setColorAt(1,QColor("#fffdfb"))
                p.fillPath(eye,fill)
                p.translate(gaze[0]*(-14 if index else 14), gaze[1]*8)
                clip = QPainterPath()
                clip.addEllipse(QRectF(-59,-71,118,140))
                p.setClipPath(clip, Qt.IntersectClip)
                if index:
                    p.scale(-1,1)
                p.drawImage(-64,-73,iris)
            p.restore()

"""Build a standalone vector animation rig. No input artwork is read or changed."""
import json
from pathlib import Path
from math import sin, cos, radians
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QLinearGradient

ROOT = Path(__file__).resolve().parents[1] / "assets" / "kimi_live"
INK = "#292550"
HAIR = "#cccaff"
GOLD = "#ffda91"
WHITE = "#fffaff"
NAVY = "#34367b"
SKIN = "#ffe7df"
SIZE = 960
layers = {}


def begin(name):
    global p
    img = QImage(SIZE, SIZE, QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    layers[name] = img
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(4, 4)


def finish():
    p.end()


def gradient(y, bottom, *colors):
    g = QLinearGradient(0, y, 0, bottom)
    for i, c in enumerate(colors):
        g.setColorAt(i/(len(colors)-1), QColor(c))
    return g


def style(fill, stroke, width):
    p.setBrush(QColor(fill) if isinstance(fill, str) else fill or Qt.NoBrush)
    p.setPen(QPen(QColor(stroke), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
             if stroke else Qt.NoPen)


def oval(x, y, rx, ry, fill, stroke=INK, width=1.6):
    style(fill, stroke, width)
    p.drawEllipse(QPointF(x, y), rx, ry)


def box(x, y, w, h, r, fill, stroke=INK, width=1.5):
    style(fill, stroke, width)
    p.drawRoundedRect(QRectF(x, y, w, h), r, r)


def path(d, fill=None, stroke=INK, width=1.6):
    style(fill, stroke, width)
    q = QPainterPath()
    tokens = iter(d.split())
    for op in tokens:
        count, fn = {"M": (2, q.moveTo), "L": (2, q.lineTo), "Q": (4, q.quadTo),
                     "C": (6, q.cubicTo), "Z": (0, q.closeSubpath)}[op]
        fn(*(float(next(tokens)) for _ in range(count)))
    p.drawPath(q)


def mirror(side):
    p.save()
    if side:
        p.translate(240, 0)
        p.scale(-1, 1)


def star(x, y, size):
    p.save()
    p.translate(x, y)
    p.scale(size, size)
    path("M 0 -1 Q .1 -.1 .8 0 Q .1 .1 0 1 Q -.1 .1 -.8 0 Q -.1 -.1 0 -1", GOLD, None)
    p.restore()


def bow(x, y, scale):
    p.save()
    p.translate(x, y)
    p.scale(scale, scale)
    for side in range(2):
        p.save()
        if side:
            p.scale(-1, 1)
        path("M 0 1 L -8 23 L -13 18 L -20 20 L -11 0", NAVY)
        path("M 0 0 Q -26 -21 -23 -5 L -21 8 Q -20 15 0 3 Z",
             gradient(-12, 9, "#6972ce", NAVY, "#232756"))
        path("M -5 1 Q -14 -3 -17 -2 Q -12 2 -5 1", "#181b4c", None)
        p.restore()
    oval(0, 0, 5, 6, GOLD)
    oval(0, 0, 3.5, 4.5, "#7875d9", INK, .8)
    oval(-1, -2, 1.3, 1.6, WHITE, None)
    p.restore()


def character():
    begin("body")
    for side in range(2):
        mirror(side)
        path("M 55 79 C 47 135 14 123 24 155 C 0 175 25 179 18 192 Q 7 209 34 215 Q 58 226 100 198 L 122 110 Z",
             gradient(110, 219, "#9992e7", HAIR, "#817fd7"), INK, 2)
        path("M 54 120 C 46 147 14 147 38 172 C 60 194 9 199 42 212 Q 65 220 71 202 C 59 211 53 191 71 181",
             HAIR, "#6661af", 1.3)
        path("M 33 149 Q 17 157 35 168 Q 30 157 42 150", "#eeebff", None)
        p.restore()
    path("M 65 209 Q 68 153 108 143 L 132 143 Q 172 150 175 209 Z", WHITE)
    for side in range(2):
        mirror(side)
        path("M 111 144 Q 57 145 46 197 Q 50 215 84 206 L 109 164 Z", NAVY)
        path("M 51 190 Q 77 199 96 165", None, GOLD, 1.5)
        star(69, 176, 6)
        oval(65, 198, 14, 12, WHITE)
        p.restore()
    bow(120, 160, .8)
    for i in (181, 191, 201):
        oval(120, i, 2.3, 2.3, GOLD, INK, .9)
    finish()
    begin("head")
    oval(120, 87, 85, 73, gradient(22, 160, "#e7e3ff", HAIR, "#8683ce"), INK, 2.4)
    for a in range(-64, 65, 16):
        t = radians(a)
        oval(120+78*sin(t), 94-75*cos(t), 14, 13, WHITE)
    oval(120, 95, 84, 74, NAVY)
    oval(120, 99, 83, 70, gradient(21, 144, "#eeebff", HAIR, "#928cdd"))
    path("M 58 83 Q 47 155 120 155 Q 191 155 182 83 L 121 50 Z",
         gradient(77, 150, "#ffcebc", "#fff1e8", SKIN), INK, 2)
    for side in range(2):
        mirror(side)
        oval(76, 131, 10, 4, "#ffb9b8", None)
        for i in (72, 76, 80):
            p.setPen(QPen(QColor("#e97b83"), .85))
            p.drawLine(i+1, 129, i-1, 133)
        path("M 94 35 C 25 52 48 94 31 111 Q 35 110 41 106 Q 30 140 66 152 Q 49 139 57 119 Q 64 97 83 87 Q 94 73 94 35",
             gradient(50, 150, "#dcd9ff", "#afaafa", "#8383da"))
        path("M 48 95 Q 46 75 63 61 Q 54 86 56 90 L 51 87", "#eeedff", None)
        path("M 73 92 Q 84 84 94 91", None, "#8269a0", 1.4)
        p.restore()
    path("M 80 50 C 87 25 151 19 166 53 Q 175 74 189 92 Q 154 91 140 71 Q 141 80 155 88 Q 131 85 116 61 Q 115 84 129 101 Q 98 95 99 62 Q 92 83 72 90 Q 81 74 80 50",
         gradient(33, 102, "#e4dfff", "#cbc8ff", "#a39df6"), "#504a91", 1.4)
    path("M 85 49 Q 105 29 134 37 L 126 41 L 127 45 Q 103 41 85 49", "#f8f5ff", None)
    path("M 104 58 Q 104 82 118 91", None, "#a19ce3", 1)
    bow(185, 66, .96)
    path("M 176 22 C 150 16 142 57 175 55 Q 190 54 192 38 C 179 55 155 34 176 22 Z",
         gradient(20, 57, "#fffefa", GOLD), INK, 1.8)
    for i in range(4):
        oval(191+i, 83+6*i, 2.3, 2.6, GOLD, INK, 1)
    oval(195, 109, 4, 6, WHITE, INK, 1.2)
    star(146, 54, 5)
    path("M 114 134 Q 120 140 126 134", None, "#a24255", 1.8)
    finish()
    for name in ("eye_mask", "eyes_open", "pupils", "eyes_half", "eyes_closed"):
        begin(name)
        for side in range(2):
            mirror(side)
            if name == "pupils":
                oval(91, 112, 12.4, 15.2, gradient(99, 126, "#2e256c", "#685bd1", "#e994f4"), INK, 1)
                oval(91, 109, 4.3, 8, "#27205d", None)
                oval(87, 104, 4, 3.5, WHITE, None)
                oval(97, 119, 2, 2, WHITE, None)
            elif name in ("eye_mask", "eyes_open"):
                oval(91, 112, 17, 15.5, WHITE, None)
                if name == "eyes_open":
                    path("M 73 114 Q 77 89 107 104 Q 99 90 81 96 L 77 92 L 78 98 Q 74 102 67 100 Z", INK)
            elif name == "eyes_half":
                path("M 75 111 Q 91 128 106 111 Q 89 116 75 111", "#7363ad", INK, 2)
            else:
                path("M 74 116 Q 90 106 105 116", None, INK, 3.2)
            p.restore()
        finish()
    begin("smile")
    path("M 111 132 Q 120 129 129 132 Q 127 144 120 144 Q 113 144 111 132 Z", "#f58290", "#91364b")
    finish()


def desk():
    begin("desk")
    box(10, 207, 220, 27, 12, "#cbc8ff", INK, 2)
    box(34, 199, 170, 29, 5, NAVY, INK, 2)
    for row in range(3):
        for i in range(12):
            if row == 2 and 3 <= i <= 8:
                continue
            box(40+i*13.3, 201+row*8, 11.9, 7, 2, WHITE if 0 < i < 11 else "#9998ed", INK, .8)
    box(80, 217, 78, 7, 2, GOLD, INK, .8)
    finish()
    begin("front")
    box(35, 226, 168, 3, 1.5, "#5655af", INK, 1)
    finish()
    for side, name in enumerate(("left", "right")):
        for i, shift in enumerate((0, 13, 7)):
            begin(name+str(i))
            mirror(side)
            p.translate(0, shift)
            oval(70, 187, 14, 11, "#e1ddff")
            oval(72, 184, 11, 9, WHITE)
            oval(67, 185, 2.3, 2.3, GOLD, INK, 1)
            path("M 75 185 C 81 169 102 175 103 191 Q 103 198 96 196 Q 91 201 87 197 Q 79 200 78 193 Q 72 192 75 185 Z",
                 gradient(177, 199, "#fff6ed", SKIN, "#ffafa7"), INK, 1.7)
            path("M 96 196 L 95 189 M 87 197 L 86 190", None, "#ab666c", 1)
            p.restore()
            finish()


def export():
    (ROOT / "parts").mkdir(parents=True, exist_ok=True)
    character()
    desk()
    for k, im in layers.items():
        assert im.save(str(ROOT / "parts" / (k + ".png")))
    preview = QImage(SIZE, SIZE, QImage.Format_ARGB32_Premultiplied)
    preview.fill(0)
    q = QPainter(preview)
    for key in ("body", "head", "eyes_open", "pupils", "desk", "left0", "right0", "front"):
        q.drawImage(0, 0, layers[key])
    q.end()
    assert preview.save(str(ROOT/"moon.png"))
    files = {k: f"parts/{k}.png" for k in layers}
    rig = {k: files[k] for k in ("body", "desk", "front", "smile")}
    head = {k: v for k, v in files.items() if k.startswith("eye") or k == "pupils"}
    head.update(image=files["head"], pivot=[480, 580], eye_center=[480, 448], travel=[20, 11])
    hands = {side: [files[side+str(i)] for i in range(3)] for side in ("left", "right")}
    rig.update(schema=1, canvas=[SIZE, SIZE], head=head, hands=hands)
    manifest = dict(schema=1, id="kimi_live", name="Kimi", title="月奏 · 分层版", order=10,
                    accent=NAVY, kind="static", image="moon.png", anchor=[.5, 1])
    for name, data in (("manifest", manifest), ("rig", rig)):
        (ROOT / (name+".json")).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    export()

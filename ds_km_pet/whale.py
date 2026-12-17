"""Articulate the original whale at render time in the illustrator's coordinates."""
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QImage, QPainter, QColor, QPainterPath, QPen, QLinearGradient

from .reactions import paint_expression


def path(x, y, *segments):
    shape = QPainterPath(QPointF(x, y))
    for segment in segments:
        if len(segment) == 2:
            shape.lineTo(*segment)
        else:
            shape.cubicTo(*segment)
    shape.closeSubpath()
    return shape


class Layer:
    """Rasterize a cut once, keeping only its bounding box at 1/2 resolution."""
    def __init__(self, source, region):
        self.rect = region.boundingRect().adjusted(-2, -2, 2, 2).toAlignedRect()
        self.image = QImage((self.rect.width()+1)//2, (self.rect.height()+1)//2,
                            QImage.Format_ARGB32_Premultiplied)
        self.image.fill(0)
        q = QPainter(self.image)
        q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        q.scale(self.image.width()/self.rect.width(), self.image.height()/self.rect.height())
        q.translate(-self.rect.topLeft())
        q.setClipPath(region)
        q.drawImage(0, 0, source)
        q.end()

    def draw(self, p):
        p.drawImage(self.rect, self.image)


# Six columns and one shared thumb key. Each anchor is in illustration space.
KEYS = ((353, 1164), (456, 1145), (540, 1164), (628, 1164),
        (722, 1145), (821, 1164), (587, 1185))


class Whale:
    size = (1254, 1254)
    center = (606, 648)
    layers = {"smile": True}

    def __init__(self, source):
        # Only the iris needs full resolution at draw time.
        self.iris = source.copy(426, 583, 116, 138)
        self.head = path(0, 0, (1254, 0), (1254, 704), (967, 704),
                         (861, 774), (778, 803, 694, 824, 608, 824),
                         (522, 824, 415, 811, 349, 776), (0, 764))
        self.tail = path(968, 698, (1254, 698), (1254, 965), (1042, 965),
                         (1019, 942), (1042, 900, 1004, 884, 968, 837))
        self.hand = path(382, 1095, (393, 1040, 490, 1030, 517, 1094),
                         (524, 1107, 514, 1114, 512, 1114), (511, 1132, 494, 1132, 491, 1126),
                         (481, 1137, 467, 1134, 465, 1128), (461, 1138, 445, 1138, 440, 1131),
                         (424, 1142, 414, 1129, 406, 1119), (388, 1122, 381, 1114, 382, 1095))
        self.other = path(684, 1092, (712, 1030, 803, 1041, 819, 1094),
                          (823, 1112, 813, 1122, 796, 1120), (788, 1136, 777, 1141, 762, 1132),
                          (746, 1142, 739, 1134, 733, 1130), (724, 1138, 710, 1135, 705, 1126),
                          (690, 1132, 681, 1109, 684, 1092))
        self.mouse = path(894, 1174, (881, 1106, 1029, 1104, 1032, 1185),
                          (1037, 1238, 906, 1240, 894, 1174))
        self.under = path(205, 666, (965, 681), (962, 863), (226, 855))
        whole = QPainterPath()
        whole.addRect(0, 0, *self.size)
        self.base = whole.subtracted(self.head).subtracted(self.tail)
        # Overlap the tail root so the two opaque edges never leave a hairline.
        self.tail.addRect(QRectF(1044, 965, 92, 24))
        self.curl = path(504, 0, (738, 0), (738, 103), (583, 104),
                         (578, 135, 597, 190, 607, 219), (552, 158), (504, 102))
        self.head = self.head.subtracted(self.curl)
        # Rebuild the occluded lace, key bed and mat once behind the movable hands.
        back = source.copy()
        q = QPainter(back)
        q.setRenderHint(QPainter.Antialiasing)
        q.setPen(Qt.NoPen)
        q.setBrush(QColor("#a0bdff"))
        q.drawRoundedRect(QRectF(891, 1153, 146, 73), 22, 22)
        q.setBrush(QColor("#223480"))
        q.drawPath(path(881, 1151, (906, 1117), (1026, 1120), (1022, 1151)))
        for x in (380, 681):
            g = QLinearGradient(x, 1036, x, 1126)
            for t, c in ((0, "#c3c8f7"), (.4, "#ffffff"), (1, "#919edd")):
                g.setColorAt(t, QColor(c))
            q.setBrush(g)
            q.drawRoundedRect(QRectF(x, 1050, 141, 80), 42, 33)
        q.setBrush(QColor("#1b306f"))
        q.drawPath(path(350,1113, (815,1113), (834,1136), (337,1136)))
        for j in range(12):
            x = 345 + j*40
            q.setPen(QPen(QColor("#273771"), 3))
            q.setBrush(QColor("#a6b6e5"))
            q.drawRoundedRect(QRectF(x,1115,39,21), 5, 5)
            q.setPen(Qt.NoPen)
            q.setBrush(QColor("#fafbff" if 0 < j < 11 else "#5286ec"))
            q.drawRoundedRect(QRectF(x+3,1116,33,13), 4, 4)
        q.end()
        for name in ("base", "head", "under", "tail", "hand", "other", "mouse", "curl"):
            setattr(self, name, Layer(back if name == "base" else source, getattr(self, name)))

    def paint(self, p, pose, gaze, face):
        def part(region, dx=0, dy=0, degrees=0, pivot=(606, 814)):
            p.save()
            p.translate(pivot[0]+dx, pivot[1]+dy)
            p.rotate(degrees)
            p.translate(-pivot[0], -pivot[1])
            region.draw(p)
            p.restore()

        p.save()
        scale = 219 / self.size[0]
        p.translate(120 - 219/2, 234 - 219)
        p.scale(scale, scale)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#1a2e87"))
        part(self.under)
        p.drawEllipse(QRectF(1014, 911, 94, 91))
        part(self.tail, degrees=face.fin + face.lift * .55, pivot=(1080, 967))
        part(self.base)
        p.save()
        p.translate(606 + face.grip*15, 814 - face.lift*.62/scale)
        p.rotate(face.tilt*.65 + face.grip*2)
        p.translate(-606, -814)
        p.setBrush(QColor("#eef0ff"))
        p.drawEllipse(QRectF(529, 127, 54, 59))
        p.setBrush(QColor("#2139a3"))
        p.drawEllipse(QRectF(571, 210, 60, 27))
        part(self.head)
        part(self.curl, degrees=-face.fin*.45-face.tilt*.6, pivot=(604,217))
        for i in range(2):
            p.save()
            if i:
                p.translate(1211, 0)
                p.scale(-1, 1)
            eye = path(398, 652, (404, 608, 461, 562, 527, 600),
                       (561, 634, 561, 706, 501, 717), (435, 729, 400, 694, 398, 652))
            p.setClipPath(eye)
            if face.lids != "open" or (i == 0 and face.mood == "wink"):
                p.fillPath(eye, QColor("#ffefe5"))
            else:
                fill = QLinearGradient(0, 583, 0, 690)
                fill.setColorAt(0, QColor("#b4b7dc"))
                fill.setColorAt(.65, QColor("#ffffff"))
                p.fillPath(eye, fill)
                p.translate(gaze[0]*(-22 if i else 22), gaze[1]*13)
                iris = QPainterPath()
                iris.addEllipse(QRectF(427, 584, 113, 135))
                p.setClipPath(iris, Qt.IntersectClip)
                p.drawImage(426, 583, self.iris)
            p.restore()
            if face.lids != "open" or (i == 0 and face.mood == "wink"):
                p.save()
                if i:
                    p.translate(1211, 0)
                    p.scale(-1, 1)
                lid = path(348, 601, (394, 567), (437, 544), (500, 554), (562, 627),
                           (549, 662), (504, 757, 381, 741, 365, 643))
                p.setClipPath(lid)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#ffefe5"))
                p.drawEllipse(QRectF(350, 550, 204, 177))
                p.setClipping(False)
                p.setPen(QPen(QColor("#241633"), 15, Qt.SolidLine, Qt.RoundCap))
                arc = QPainterPath(QPointF(391, 649))
                arc.cubicTo(420, 678 if face.mood == "sleep" else 597, 496,
                            678 if face.mood == "sleep" else 597, 531, 645)
                p.drawPath(arc)
                p.restore()
        if face.smile:
            p.setPen(QPen(QColor("#9e3142"), 5))
            p.setBrush(QColor("#ff858e"))
            p.drawPath(path(570, 733, (589, 724, 624, 724, 643, 733), (640, 792, 575, 792, 570, 733)))
        paint_expression(p, face, self.center, 121)
        p.restore()
        p.setPen(Qt.NoPen)
        grip = face.grip * (1 - pose[1])
        mx = grip * (32*gaze[0] - 7)
        my = grip * (16*gaze[1] - 4) + (8 if face.mouse else 0)
        part(self.mouse, mx, my)
        if face.mouse or face.wheel:
            p.setBrush(QColor("#6effff"))
            x = 963 if face.wheel else 925 if face.mouse == 1 else 1001
            p.drawEllipse(QPointF(x+mx, 1192+my+face.wheel*11), 17, 13)
        for side, depth in enumerate(pose):
            zone = face.zones[side]
            x, y = KEYS[zone]
            width = 268 if zone == 6 else 49
            if depth > .02:
                p.save()
                p.setOpacity(min(1., depth*1.8))
                p.setBrush(QColor(28, 230, 255, 160))
                p.drawRoundedRect(QRectF(x-width/2-13, y-19, width+26, 44), 11, 11)
                p.setBrush(QColor("#ffcb54" if face.fast else "#45f5ff"))
                p.drawRoundedRect(QRectF(x-width/2, y-8+depth*4, width, 22), 5, 5)
                p.setBrush(QColor("#fffce9"))
                p.drawRoundedRect(QRectF(x-width/2+4, y-6+depth*4, width-8, 7), 3, 3)
                p.restore()
            home = 752 if side else 450
            reach = depth * (2-depth)
            dx = (x-home)*reach
            dy = (y-1120)*depth - 12*(reach-depth)
            if side:
                dx += (961-home)*grip + mx
                dy += 45*grip - 62*grip*(1-grip)*4 + my + 12*face.wheel
            # Elbow stays on the desk. The forearm stretches to meet the cuff.
            sx = 829 if side else 376
            wrist = home + dx + (31 if side else -31)
            end = QPointF(wrist, 1082+dy)
            sleeve = QPainterPath(QPointF(sx, 1027))
            sleeve.quadTo(QPointF(.54*sx+.46*wrist, 1068+dy*.7), end)
            p.setBrush(Qt.NoBrush)
            for color, weight in (("#101638", 106), ("#202657", 96), ("#303b75", 70)):
                p.setPen(QPen(QColor(color), weight, Qt.SolidLine, Qt.RoundCap))
                p.drawPath(sleeve)
            p.setPen(QPen(QColor("#172455"), 5))
            p.setBrush(QColor("#e1e6ff"))
            p.drawEllipse(end, 62, 55)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(end-QPointF(0,13), 53, 37)
            p.setPen(QPen(QColor("#673812"), 3))
            p.setBrush(QColor("#ffd778"))
            p.drawEllipse(end+QPointF(49 if side else -49, -3), 9, 10)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(12, 31, 81, 72))
            p.drawEllipse(QPointF(home+dx, 1131+dy), 56, 11)
            part(self.other if side else self.hand, dx, dy, -dx*.055, (home,1094))
            if depth > .18:
                # Visible along the front edge even with a finger covering the key.
                p.save()
                p.setOpacity(min(1., depth*1.6))
                p.setBrush(QColor("#ffd670" if face.fast else "#55faff"))
                p.drawRoundedRect(QRectF(x-width/2,1206,width,14), 6, 6)
                p.setBrush(QColor("#fffefa"))
                p.drawRoundedRect(QRectF(x-width/2+5,1207,width-10,5), 2, 2)
                p.restore()
        p.restore()

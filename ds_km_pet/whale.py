"""Articulate the original whale at render time in the illustrator's coordinates."""
from math import sin, cos, radians
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QImage, QPainter, QColor, QPainterPath, QPen, QLinearGradient

from .reactions import paint_expression
from .hairpins import EMPTY, draw_pins
from .keycaps import Palette, keybed


def path(x, y, *segments):
    shape = QPainterPath(QPointF(x, y))
    for segment in segments:
        if len(segment) == 2:
            shape.lineTo(*segment)
        else:
            shape.cubicTo(*segment)
    shape.closeSubpath()
    return shape


def paths_from_data(data, names):
    if data.get("canvas") != list(Whale.size):
        raise ValueError("头部画布尺寸错误")
    paths = []
    for key in names:
        points = data[key]
        if (not isinstance(points, list) or not 4 <= len(points) <= 64
                or any(not isinstance(row, list) or len(row) not in (2,6)
                       or any(type(n) is not int or not 0 <= n <= 1254 for n in row)
                       for row in points) or len(points[0]) != 2):
            raise ValueError("头部路径错误")
        paths.append(path(*points[0], *points[1:]))
    return paths


def head_paths(data):
    paths = paths_from_data(data, ("face", "hair", "neck"))
    if not all(p.contains(QPointF(600,770)) for p in paths):
        raise ValueError("遮挡路径不完整")
    return paths


def eyelid_paths(data):
    names = ("closed","rest","half")
    paths = paths_from_data(data,names)
    if any(not QRectF(340,540,220,180).contains(p.boundingRect()) for p in paths):
        raise ValueError("眼睑位置超出眼部范围")
    return dict(zip(names,paths))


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
        (722, 1145), (821, 1164), (596, 1121))


class Whale:
    desk_motion = True
    palette = Palette()
    size = (1254, 1254)
    center = (606, 648)
    layers = {"smile": True}

    def __init__(self, source, head=None, keyboard=None, eyelids=None, parts=None):
        self.parts = parts
        self.eyelids = eyelids or {}
        self.eye = path(398, 652, (404, 608, 461, 562, 527, 600),
                        (561, 634, 561, 706, 501, 717), (435, 729, 400, 694, 398, 652))
        self.eye_fill = QLinearGradient(0,583,0,690)
        self.eye_fill.setColorAt(0,QColor("#b4b7dc"))
        self.eye_fill.setColorAt(.65,QColor("#ffffff"))
        self.iris_clip = QPainterPath()
        self.iris_clip.addEllipse(QRectF(427,584,113,135))
        self.caps = keyboard[0] if keyboard else {}
        self.board = keybed(*keyboard) if keyboard else keybed()
        # Only the iris needs full resolution at draw time.
        self.iris = source.copy(426, 583, 116, 138)
        self.articulated = head is not None
        self.head = head[0] if head else QPainterPath()
        self.curl = path(504, 0, (738, 0), (738, 103), (583, 104),
                         (578, 135, 597, 190, 607, 219), (552, 158), (504, 102))
        self.head = self.head.subtracted(self.curl)
        if not head:
            self.curl = QPainterPath()
        if parts:
            self.head = Layer(source, self.head)
            self.curl = Layer(source, self.curl)
            return
        self._legacy_layers(source, head)

    def _legacy_layers(self, source, head):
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
        whole = QPainterPath()
        whole.addRect(0, 0, *self.size)
        crown = path(0,0,(1254,0),(1254,698),(966,698),(943,660),
                     (927,585),(259,585),(236,667),(224,703),(0,703))
        self.base = whole.subtracted(crown if head else self.head).subtracted(self.tail)
        # Overlap the tail root so the two opaque edges never leave a hairline.
        self.tail.addRect(QRectF(1044, 965, 92, 24))
        # Rebuild the occluded lace and mat behind the movable hands.
        back = source.copy()
        q = QPainter(back)
        q.setRenderHint(QPainter.Antialiasing)
        q.setPen(Qt.NoPen)
        if head:
            # Extend the hair behind the cheek locks, then bring the collar
            # forward. The moving face owns the complete jaw outline.
            hair = QLinearGradient(0,620,0,830)
            hair.setColorAt(0,QColor("#233ba3"))
            hair.setColorAt(1,QColor("#101c58"))
            q.fillPath(head[1],hair)
            for x,sign in ((380,1),(831,-1)):
                q.fillPath(path(x,675,(x+sign*17,755),(x+sign*46,804),
                                (x+sign*29,750)),QColor("#101846"))
                q.fillPath(path(x-sign*122,628,(x-sign*126,703,x-sign*80,741,x+sign*14,751),
                                (x-sign*60,721,x-sign*79,709,x-sign*122,628)), QColor("#152365"))
                q.fillPath(path(x-sign*116,651,(x-sign*111,704,x-sign*82,725,x-sign*23,741),
                                (x-sign*90,714,x-sign*91,699,x-sign*116,651)), QColor("#325dd3"))
            q.fillPath(path(498,790,(711,790),(669,828),(539,828)), QColor("#131c54"))
            q.setPen(QPen(QColor("#13133c"),4))
            q.setBrush(QColor("#d2d3fc"))
            q.drawPath(path(525,844,(544,817),(663,817),(683,844),(605,856)))
            neck = QLinearGradient(0,755,0,845)
            neck.setColorAt(0,QColor("#cb7877"))
            neck.setColorAt(1,QColor("#ffddd1"))
            q.setPen(QPen(QColor("#401932"),4))
            q.setBrush(neck)
            q.drawPath(head[2])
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
        q.end()
        for name in ("base", "head", "tail", "hand", "other", "mouse", "curl"):
            setattr(self, name, Layer(back if name == "base" else source, getattr(self, name)))

    def paint_head(self, p, part, mobile, gaze, face):
        p.setBrush(QColor("#eef0ff"))
        p.drawEllipse(QRectF(529, 127, 54, 59))
        p.setBrush(QColor("#2139a3"))
        p.drawEllipse(QRectF(571, 210, 60, 27))
        part(self.head)
        part(self.curl, degrees=face.curl if mobile else 0, pivot=(604,217))
        for i in range(2):
            p.save()
            if i:
                p.translate(1211, 0)
                p.scale(-1, 1)
            p.setClipPath(self.eye)
            if face.lids != "open" or (i == 0 and face.mood == "wink"):
                p.fillPath(self.eye, QColor("#ffefe5"))
            else:
                p.fillPath(self.eye, self.eye_fill)
                p.translate(gaze[0]*(-22 if i else 22), gaze[1]*13)
                p.setClipPath(self.iris_clip, Qt.IntersectClip)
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
                state = "rest" if face.mood == "sleep" else "half" if face.lids == "half" else "closed"
                line = self.eyelids.get(state)
                if line is None:
                    line = path(382,644,(420,656,480,656,532,644),(480,673,420,673,382,644))
                p.fillPath(line,QColor("#241633"))
                p.restore()
        if face.smile:
            p.setPen(QPen(QColor("#9e3142"), 5))
            p.setBrush(QColor("#ff858e"))
            p.drawPath(path(570, 733, (589, 724, 624, 724, 643, 733), (640, 792, 575, 792, 570, 733)))

    def paint(self, p, pose, gaze, face, skin_id="", pins=EMPTY):
        def part(region, dx=0, dy=0, degrees=0, pivot=(606, 814)):
            p.save()
            p.translate(pivot[0]+dx, pivot[1]+dy)
            p.rotate(degrees)
            p.translate(-pivot[0], -pivot[1])
            region.draw(p)
            p.restore()

        p.save()
        scale = 219 / self.size[0]
        origin = (120 - 219/2, 234 - 219)
        p.translate(*origin)
        p.scale(scale, scale)
        p.setPen(Qt.NoPen)
        mobile = self.articulated and not face.quiet
        grip = face.grip if mobile else 0
        rise = max(-5,min(7.5,face.lift)) if mobile else 0
        turn = max(-4,min(4, face.tilt*.65 + grip*2)) if mobile else 0
        if self.parts:
            self.parts.body(p, face, grip*15, -rise*.62/scale, turn)
        else:
            p.setBrush(QColor("#1a2e87"))
            p.drawPath(path(1016,935,(1027,910,1083,910,1100,925),
                            (1126,979),(1093,1002),(1037,984)))
            part(self.tail, degrees=face.fin + face.lift * .55, pivot=(1080, 967))
            if self.articulated:
                p.setBrush(QColor("#1b3188"))
                p.setPen(QPen(QColor("#0e153e"),4))
                p.drawPath(path(183,736,(190,670,248,613,294,608),(297,704),
                                (230,673,205,691,183,736)))
                p.drawPath(path(898,614,(952,616,972,673,963,740),(948,702,932,692,899,700)))
            part(self.base)
        p.setPen(Qt.NoPen)
        p.drawImage(307,1108,self.board)
        if face.precise and face.flash in self.caps:
            cap = self.caps[face.flash]
            # Reduce the visible front edge as the finger descends.
            travel = max((pose[i] for i,k in enumerate(face.targets) if k == face.flash),
                         default=0)
            tile = QRectF(cap.x-cap.width/2,cap.y-7,cap.width,14)
            p.setBrush(QColor(self.palette.bed))
            p.drawRoundedRect(tile, 4, 4)
            p.setBrush(QColor(self.palette.modifier))
            p.drawRoundedRect(tile.adjusted(0, 4*travel, 0, 0), 4, 4)
            p.setBrush(QColor(self.palette.light))
            p.drawRoundedRect(tile.adjusted(0, 4*travel, 0, -4+4*travel), 4, 4)
        p.save()
        p.translate(606 + grip*15, 814 - rise*.62/scale)
        p.rotate(turn)
        p.translate(-606, -814)
        self.paint_head(p, part, mobile, gaze, face)
        draw_pins(p, skin_id, pins, origin, scale)
        paint_expression(p, face, self.center, 121, bool(pins[0]))
        p.restore()
        p.setPen(Qt.NoPen)
        grip = face.grip if face.returning else face.grip * (1 - pose[1])
        mx = grip * (32*gaze[0] - 7)
        my = grip * (16*gaze[1] - 4) + (8 if face.mouse else 0)
        if self.parts:
            self.parts.mouse(p, mx, my)
        else:
            part(self.mouse, mx, my)
        if face.mouse or face.wheel:
            p.setBrush(QColor(self.palette.light))
            x = 963 if face.wheel else 925 if face.mouse == 1 else 1001
            p.drawEllipse(QPointF(x+mx, 1192+my+face.wheel*11), 17, 13)
        for side, depth in enumerate(pose):
            zone = face.zones[side]
            cap = self.caps.get(57 if zone == 6 else face.targets[side])
            x, y = (cap.x,cap.y) if cap else KEYS[zone]
            width = cap.width if cap else 268 if zone == 6 else 49
            if depth > .02 and zone == 6 and face.targets[side] is None:
                p.setBrush(QColor("#ffcb54" if face.fast else self.palette.light))
                p.drawRoundedRect(QRectF(x-width/2,y-7,width,15),4,4)
            elif depth > .02 and not cap:
                p.save()
                p.setOpacity(min(1., depth*1.8))
                glow = QColor(self.palette.light)
                glow.setAlpha(160)
                p.setBrush(glow)
                p.drawRoundedRect(QRectF(x-width/2-13, y-19, width+26, 44), 11, 11)
                p.setBrush(QColor("#ffcb54" if face.fast else self.palette.light))
                p.drawRoundedRect(QRectF(x-width/2, y-8+depth*4, width, 22), 5, 5)
                p.setBrush(QColor("#fffce9"))
                p.drawRoundedRect(QRectF(x-width/2+4, y-6+depth*4, width-8, 7), 3, 3)
                p.restore()
            home = 752 if side else 450
            reach = depth if side and face.returning else depth * (2-depth)
            dx = (x-home)*reach
            dy = (y-1120)*depth - 12*(reach-depth)
            if cap:
                # Rotate the fingertip with the wrist so its tip lands at
                # the same cap center used by the highlight and label.
                angle = radians(-(x-home)*.055)
                dx += (39*sin(angle) - (0 if side else 4)*cos(angle))*reach
                dy += (26-39*cos(angle) - (0 if side else 4)*sin(angle))*depth
            if side:
                dx += (961-home)*grip + mx
                dy += 45*grip - 62*grip*(1-grip)*4 + (my + 12*face.wheel)*(1-depth)
            if self.parts:
                self.parts.arm(p, side, depth, home+dx, 1094+dy, -dx*.055, grip)
            else:
                # Elbow stays on the desk. The forearm stretches to meet the cuff.
                sx = 829 if side else 376
                wrist = home + dx + (31 if side else -31)
                end = QPointF(wrist, 1082+dy)
                sleeve = QPainterPath(QPointF(sx, 1027))
                bend = min(1,abs(wrist-sx)/160)
                sleeve.quadTo(QPointF(.54*sx+.46*wrist, 1068+dy*.7-32*bend), end)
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
                if bend > .5:
                    p.setPen(QPen(QColor("#bcc5ec"),4,Qt.SolidLine,Qt.RoundCap))
                    for k in (-1,1):
                        p.drawLine(end+QPointF(k*31,-40),end+QPointF(k*22,-26))
                p.setPen(QPen(QColor("#673812"), 3))
                p.setBrush(QColor("#ffd778"))
                p.drawEllipse(end+QPointF(49 if side else -49, -3), 9, 10)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(12, 31, 81, 72))
                p.drawEllipse(QPointF(home+dx, 1131+dy), 56, 11)
                if side and grip > .83:
                    # Longer index finger over the wheel, thumb around the shell.
                    p.save()
                    p.translate(home+dx,1094+dy)
                    p.rotate(-dx*.055)
                    palm = QLinearGradient(0,-44,0,51)
                    palm.setColorAt(0,QColor("#fffcf3"))
                    palm.setColorAt(1,QColor("#ffccbd"))
                    p.setPen(QPen(QColor("#662a30"),4,Qt.SolidLine,Qt.RoundCap))
                    p.setBrush(palm)
                    p.drawPath(path(-65,8,(-55,-60,47,-63,63,-2),
                                    (74,30,54,42,43,24),(47,48,26,54,19,38),
                                    (20,57,-4,61,-9,40),(-12,66,-39,63,-40,33),
                                    (-42,6),(-54,41,-78,32,-65,8)))
                    for x,y in ((-9,40),(19,38),(43,24)):
                        p.drawLine(QPointF(x,y),QPointF(x-5,y-24))
                    p.restore()
                else:
                    part(self.other if side else self.hand, dx, dy, -dx*.055, (home,1094))
            if depth > .18 and not cap and zone != 6:
                # Visible along the front edge even with a finger covering the key.
                p.save()
                p.setOpacity(min(1., depth*1.6))
                p.setBrush(QColor("#ffd670" if face.fast else self.palette.light))
                p.drawRoundedRect(QRectF(x-width/2,1206,width,14), 6, 6)
                p.setBrush(QColor("#fffefa"))
                p.drawRoundedRect(QRectF(x-width/2+5,1207,width-10,5), 2, 2)
                p.restore()
        if face.precise and face.flash in self.caps and face.flash != 57:
            cap = self.caps[face.flash]
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(self.palette.light))
            p.drawRoundedRect(QRectF(cap.x-cap.width/2,1205,cap.width,15),6,6)
            p.setBrush(QColor("#fffeeb"))
            p.drawRoundedRect(QRectF(cap.x-cap.width/2+4,1206,cap.width-8,6),3,3)
        p.restore()

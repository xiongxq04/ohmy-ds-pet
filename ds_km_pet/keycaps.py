"""US physical positions only. Never derive characters from text or modifiers."""
from dataclasses import dataclass
from math import ceil, sin, pi

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPen, QImage, QPainter, QPainterPath


# Physical order from the typist's seat: number row first, left to right.
# Each tuple specifies scan code, fixed label, row, starting unit, width in units.
KEYS = [(first+i, label, row, indent+i, 1)
        for row,(first,letters,indent) in enumerate((
            (2,"1234567890",.35), (16,"QWERTYUIOP",1.1),
            (30,"ASDFGHJKL",1.35), (44,"ZXCVBNM",1.85)))
        for i,label in enumerate(letters)]
KEYS += [(14,"⌫",0,10.35,1.65), (28,"↵",2,10.35,1.65), (57,"Space",4,2,7.5)]
LABELS = {scan: text for scan,text,*_ in KEYS}


@dataclass(frozen=True)
class Cap:
    x: float
    y: float
    width: float


def layout(data):
    rows = data["rows"]
    if data.get("canvas") != [1254,1254] or not isinstance(rows,list) or len(rows) != 5:
        raise ValueError("键盘画布或行数错误")
    for i,row in enumerate(rows):
        if (not isinstance(row,list) or len(row) != 4 or any(type(n) is not int for n in row)
                or not 340 <= row[0] <= 375 or not 35 <= row[2] <= 41
                or not 10 <= row[3] <= 14 or not 1118 <= row[1] <= 1194
                or i and row[1]-rows[i-1][1] < 15):
            raise ValueError("键盘坐标错误")
    return project_keys(rows), rows


def project_keys(rows):
    """Rotate the layout on the desk before projecting it into the illustration.

    Rows are stored in screen order, narrow (pet) to wide (viewer). Keep the
    case, keycap lighting and all floating text in the viewer's coordinates.
    """
    caps = {}
    for scan,_,i,offset,units in KEYS:
        x,y,pitch,_ = rows[4-i]
        caps[scan] = Cap(x + (12-offset-units/2)*pitch, y, pitch*units-3)
    return caps


@dataclass(frozen=True)
class Palette:
    bed: str = "#192e70"
    rim: str = "#788dd4"
    modifier: str = "#537aea"
    space: str = "#78d9fc"
    wide: str = "#779ffc"
    key: str = "#f3f6ff"
    light: str = "#35f4ff"
    ink: str = "#172e77"


def keybed(caps=None, rows=None, palette=Palette()):
    """Paint once, sized to the small desk patch. Fill gaps with modifier keys."""
    if rows is None:
        # Decorative fallback only. Missing geometry must not enable precise input.
        rows = [(365-5*i,1121+17.5*i,37+.75*i,13) for i in range(5)]
        caps = project_keys(rows)
    image = QImage(562,96,QImage.Format_ARGB32_Premultiplied)
    image.fill(0)
    p = QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(-307,-1108)
    p.setPen(Qt.NoPen)
    # Cover the original illustrated keys, including its viewer-facing spacebar.
    case = QPainterPath()
    case.moveTo(349,1112)
    case.lineTo(825,1112)
    case.lineTo(860,1199)
    case.lineTo(316,1199)
    case.closeSubpath()
    p.fillPath(case,QColor(palette.bed))
    for i,(_,y,pitch,h) in enumerate(rows):
        left, right = 349-i*6, 825+i*6
        p.setBrush(QColor(palette.bed))
        p.drawRoundedRect(QRectF(left-3,y-h/2-3,right-left+6,h+6),4,4)
        def tile(start,width,color):
            if width < 5:
                return
            r = QRectF(start,y-h/2,width,h)
            p.setBrush(QColor(palette.rim))
            p.drawRoundedRect(r,4,4)
            p.setBrush(QColor(color))
            p.drawRoundedRect(r.adjusted(1,0,-1,-4),3,3)
        def modifiers(start,span):
            # Split unlabelled ranges into separate keys. Only Space spans
            # most of a row, and it belongs next to the typist.
            count = max(1,ceil(span/(pitch*1.7)))
            step = span/count
            for j in range(count):
                tile(start+j*step,step-3,palette.modifier)
        for cap in sorted((c for c in caps.values() if c.y == y),key=lambda c:c.x):
            start = cap.x-cap.width/2
            modifiers(left,start-left)
            tile(start,cap.width,palette.space if cap == caps[57] else
                 palette.wide if cap.width>44 else palette.key)
            left = start+cap.width+3
        modifiers(left,right-left+3)
    p.end()
    return image


def label_images(palette=Palette()):
    """Fixed alphabet, independent of input. Build once on the GUI thread."""
    font = QFont("Segoe UI")
    font.setPixelSize(26)
    font.setBold(True)
    metrics = QFontMetricsF(font)
    images = {}
    for key,text in LABELS.items():
        if len(text)==1 and not metrics.inFont(text):
            text = {14:"Del",28:"Enter"}.get(key,text)
        width = max(44,round(metrics.horizontalAdvance(text))+20)
        image = QImage(width+4,48,QImage.Format_ARGB32_Premultiplied)
        image.fill(0)
        p = QPainter(image)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(2,2,width,40)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(palette.bed))
        p.drawRoundedRect(rect.translated(0,4),12,12)
        p.setBrush(QColor("#fcfdff"))
        p.setPen(QPen(QColor(palette.space),2.8))
        p.drawRoundedRect(rect,12,12)
        p.setPen(QColor(palette.ink))
        p.setFont(font)
        p.drawText(rect,Qt.AlignCenter,text)
        p.end()
        images[key] = image
    return images


class Feedback:
    """Only the current flash and up to three unexpired labels survive a frame."""
    def __init__(self, palette=Palette()):
        self.palette = palette
        self.flash = None
        self.labels = {}
        self.images = None

    def strike(self, now, key, show):
        self.flash = (key,now)
        if show:
            self.labels.pop(key,None)
            self.labels[key] = now
            if len(self.labels) > 3:
                del self.labels[next(iter(self.labels))]

    def advance(self, now, quiet):
        if self.flash and now-self.flash[1] >= 130:
            self.flash = None
        duration = 260 if quiet else 480
        for key, start in tuple(self.labels.items()):
            if now-start >= duration:
                del self.labels[key]
        return self.flash is not None or bool(self.labels)

    def draw(self, p, caps, now, quiet, width):
        if not self.labels:
            return
        if self.images is None:
            self.images = label_images(self.palette)
        p.save()
        p.setCompositionMode(QPainter.CompositionMode_SourceAtop)
        factor = max(1, 190/width)
        occupied = []
        for key,start in reversed(self.labels.items()):
            cap = caps[key]
            age = max(0,now-start)
            image = self.images[key]
            w,h = image.width()*factor/2, image.height()*factor/2
            x = 10.5+cap.x*219/1254
            y = 15+cap.y*219/1254-22-h
            if not quiet:
                y -= 12*min(1,age/480) + 3*sin(pi*min(1,age/80))
            # Stay over the opaque torso, leaving the eyes and hands clear.
            left = min(172-w,max(52,x-w/2))
            options = [QRectF(left,y,w,h),QRectF(left,144,w,h)]
            for r in occupied:
                for edge in (r.left()-w,r.right()):
                    if 52 <= edge <= 172-w:
                        options.extend((QRectF(edge,y,w,h),QRectF(edge,144,w,h)))
            rect = next((candidate for candidate in options
                         if not any(r.intersects(candidate) for r in occupied)),None)
            if rect is None:
                continue
            occupied.append(rect)
            p.setOpacity(max(0,min(1, ((260 if quiet else 480)-age)/160)))
            p.drawImage(rect,image)
        p.restore()

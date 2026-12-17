"""Facial effects attached to the local head transform, independent of desk motion."""
from math import sin, cos, pi
from PySide6.QtGui import QColor, QPainterPath, QPen, QLinearGradient
from PySide6.QtCore import Qt, QPointF, QRectF


def sparkle(p, x, y, radius, color="#ffda67"):
    p.setBrush(QColor(color))
    star = QPainterPath()
    star.moveTo(x, y-radius)
    for i in range(1, 8):
        r = radius if i % 2 == 0 else radius*.34
        star.lineTo(x+sin(i*pi/4)*r, y-cos(i*pi/4)*r)
    star.closeSubpath()
    p.drawPath(star)


def light_keys(p, pose, centers, row, w, h, fast):
    p.save()
    p.setPen(Qt.NoPen)
    for cx, depth in zip(centers, pose):
        if depth <= 0:
            continue
        p.setOpacity(min(1., depth*1.7))
        p.setBrush(QColor(64, 209, 255, 135))
        p.drawRoundedRect(QRectF(cx-1.65*w, row-h, 3.3*w, 2.6*h), h*.5, h*.5)
        for i in (-1, 0, 1):
            p.setBrush(QColor("#ffce54" if fast or i == 0 else "#5ffafc"))
            p.drawRoundedRect(QRectF(cx+w*(i-.44), row, w*.88, h), h*.23, h*.23)
    p.restore()


def paint_expression(p, face, center, radius, left_pin=False):
    p.save()
    p.translate(*center)
    p.scale(radius/25, radius/25)
    p.setPen(Qt.NoPen)
    if face.mood == "cool":
        g = QLinearGradient(0, -15, 0, 14)
        g.setColorAt(0, QColor("#3b4376"))
        g.setColorAt(1, QColor("#0d1024"))
        p.setBrush(g)
        p.setPen(QPen(QColor("#121630"), 3))
        p.drawLine(-51, -10, 51, -10)
        for x in (-25, 25):
            p.drawRoundedRect(QRectF(x-20, -12, 40, 27), 9, 9)
        p.setPen(QPen(QColor("#bfeaff"), 2))
        for x in (-25, 25):
            p.drawLine(x-11, 3, x-3, -6)
            p.drawLine(x-4, 3, x+4, -6)
    elif face.mood == "stars":
        for x in (-25, 25):
            sparkle(p, x, 0, 15)
            sparkle(p, x+9, -9, 5, "white")
    elif face.mood in ("shy", "pet", "happy", "wink"):
        p.setBrush(QColor(255, 91, 124, 110))
        for x in (-34, 34):
            p.drawEllipse(QPointF(x, 18), 12, 5)
        heart = QPainterPath(QPointF(60, -44))
        heart.cubicTo(48, -58, 37, -39, 60, -27)
        heart.cubicTo(83, -39, 72, -58, 60, -44)
        p.setBrush(QColor("#ff6689"))
        p.setPen(QPen(QColor("white"), 1.8))
        p.drawPath(heart)
    elif face.mood == "focus":
        p.setPen(QPen(QColor("#341d51"), 3, Qt.SolidLine, Qt.RoundCap))
        for x in (-1, 1):
            p.drawLine(x*14, -13, x*35, -19)
        p.setPen(Qt.NoPen)
        sparkle(p, 55, -23, 11)
        sparkle(p, 69, -35, 6, "#fffef2")
    elif face.mood == "sleep":
        p.setPen(QPen(QColor("#5c74c3"), 3.5, Qt.SolidLine, Qt.RoundCap))
        for x, y, w in ((46, -29, 8), (57, -46, 12)):
            p.drawLine(x,y,x+w,y)
            p.drawLine(x+w,y,x,y+w)
            p.drawLine(x,y+w,x+w,y+w)
    if face.accessory:
        p.translate(*((-12, -82) if left_pin else (-48, -52)))
        p.rotate(-20)
        p.setPen(QPen(QColor("#86461c"), 1.5))
        p.setBrush(QColor("#ffcd52"))
        crown = QPainterPath(QPointF(-14, 8))
        for x,y in [(-17,-8),(-8,-2),(0,-14),(8,-2),(17,-8),(14,8)]:
            crown.lineTo(x,y)
        crown.closeSubpath()
        p.drawPath(crown)
        p.setPen(Qt.NoPen)
        sparkle(p, 0, 1, 6, "#fffef5")
    p.restore()

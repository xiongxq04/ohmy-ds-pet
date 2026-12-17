"""Render a short, deterministic demo with the same motion and layers as the pet."""
import os
from pathlib import Path
from math import sin, cos

from PIL import Image
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QImage, QLinearGradient,
                           QPainter, QPainterPath, QPen)
from PySide6.QtWidgets import QApplication

from ds_km_pet.app import project_root
from ds_km_pet.controller import Motion
from ds_km_pet.skins import read_skin


def record():
    rig = read_skin(project_root() / "assets/whale_live")[2]
    motion = Motion(random_delay=lambda lo, hi: 4900)
    frames = []
    keys = {5:0, 14:0, 23:4, 32:6}
    keys.update({i*3+45:z for i,z in enumerate((2,5,0,3,1,4,2,5,0,4,1,3,0,5))})
    events = {0:"分区跟打", 32:"空格", 45:"连续输入", 92:"停手抬头",
              115:"近距离握鼠标", 148:"点击与滚轮", 176:"松手回位", 196:"大飞鱼   ·   v0.3"}
    for i in range(225):
        now = i*40
        if i in events:
            caption = events[i]
        if i in keys:
            motion.beat(now, keys[i])
        moving = 115 <= i < 176
        dx, dy = (int(84*cos((i-115)/9)), int(43*sin((i-115)/9))) if moving else (500, 0)
        gaze = motion.pointer(now, (dx,dy), dx, dy, 226, 40)
        if i in (148,156,164,170):
            motion.mouse(now, {148:1,156:2,164:3,170:4}[i])
        if i == 196:
            motion.react(now, "wink", 640)
        pose = motion.pose(now)
        face = motion.expression(now, 40, True, whale=True)
        if face.lean > 0 and motion.cursor is None:
            gaze = (0, face.lean*.64)
        image = QImage(400, 448, QImage.Format_RGB32)
        p = QPainter(image)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        wash = QLinearGradient(0,0,240,448)
        wash.setColorAt(0, QColor("#edf5ff"))
        wash.setColorAt(1, QColor("#dce2ff"))
        p.fillRect(image.rect(), wash)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#f9fbff"))
        p.drawEllipse(QRectF(27, 26, 346, 346))
        p.setBrush(QColor(37, 56, 168, 30))
        p.drawEllipse(QRectF(59, 365, 282, 18))
        p.save()
        p.translate(10, 6)
        p.scale(380/240, 380/240)
        rig.paint(p, pose, gaze, face)
        p.restore()
        if moving:
            p.save()
            p.translate(196+dx*380/240, 209+dy*380/240)
            arrow = QPainterPath(QPointF(0, 0))
            for x,y in ((0,21),(5,16),(10,25),(14,23),(9,14),(17,14)):
                arrow.lineTo(x,y)
            arrow.closeSubpath()
            p.setPen(QPen(QColor("white"), 2))
            p.setBrush(QColor("#3573ff" if face.mouse else "#102151"))
            p.drawPath(arrow)
            p.restore()
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(QRectF(115,396,170,36),18,18)
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(16)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        p.setPen(QColor("#193877"))
        p.drawText(QRectF(115,395,170,36), Qt.AlignCenter, caption)
        p.end()
        frames.append(Image.frombytes("RGB", (400,448), image.bits(), "raw", "BGRX"))
    dest = project_root() / "docs/whale-preview_v0.3.gif"
    frames[0].save(dest, save_all=True, append_images=frames[1:], loop=0, duration=40, disposal=1)
    with Image.open(dest) as saved:
        assert saved.n_frames > 150
        print(dest, saved.n_frames, dest.stat().st_size)


if __name__ == "__main__":
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication([])
    for file in ("msyh.ttc","msyhbd.ttc"):
        font = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts" / file
        if font.exists():
            QFontDatabase.addApplicationFont(str(font))
    record()

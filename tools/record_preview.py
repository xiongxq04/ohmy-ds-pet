"""Record the production rigs with synthetic motion, no desktop or input access."""
from math import sin, pi
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPainter, QColor, QLinearGradient
from PySide6.QtWidgets import QApplication

from ds_km_pet.app import project_root
from ds_km_pet.controller import Motion
from ds_km_pet.skins import read_skin


def record(destination: Path):
    root = project_root() / "assets"
    rigs = [read_skin(root / key)[2] for key in ("whale_live", "kimi_live")]
    tracks = [Motion(random_delay=lambda lo, hi: 5000) for _ in rigs]
    frames = []
    for frame in range(140):
        now = frame*40
        surface = QImage(568, 278, QImage.Format_RGB32)
        surface.fill(QColor("#f4f7ff"))
        p = QPainter(surface)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.setPen(Qt.NoPen)
        for i, (rig, motion) in enumerate(zip(rigs,tracks)):
            p.save()
            p.translate(12+278*i,12)
            gradient = QLinearGradient(0,0,266,254)
            gradient.setColorAt(0,QColor(("#d9edff","#e6e3ff")[i]))
            gradient.setColorAt(1,QColor("#fafaff"))
            p.setBrush(gradient)
            p.drawRoundedRect(QRectF(0,0,266,254),19,19)
            p.setBrush(QColor(255,255,255,114))
            p.drawEllipse(31,18,204,204)
            p.translate(13,5)
            if frame in (12, 25):
                motion.mouse(now, 1 if frame==12 else 2)
            if frame == 30:
                motion.blink(now)
            if 38 <= frame < 91 and frame%3==0:
                motion.beat(now)
            if frame == 96:
                motion.react(now, ("pet","stars")[i],1000)
            gaze = motion.look(120*sin(frame*pi/18) if frame < 36 else 0,
                               45*sin(frame*pi/12) if frame < 36 else 0,220,40)
            rig.paint(p, motion.pose(now), gaze, motion.expression(now,40,True))
            p.restore()
        p.end()
        frames.append(Image.frombytes("RGB", (568,278), surface.bits(), "raw", "BGRX"))
    frames[0].save(destination,save_all=True,append_images=frames[1:],loop=0,duration=40,
                   optimize=False,disposal=1)
    with Image.open(destination) as saved:
        print(destination, saved.n_frames, "frames")
        assert saved.n_frames >= 100


if __name__ == "__main__":
    app = QApplication([])
    record(project_root()/"docs"/"pet-preview_v0.2.gif")

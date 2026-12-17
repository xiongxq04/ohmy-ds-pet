"""Deterministic pose comparisons, no desktop or keyboard subscription."""
import os
from pathlib import Path
import argparse
from dataclasses import replace
from unittest.mock import patch

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QPainter, QColor, QFontDatabase

from ds_km_pet.app import project_root
from ds_km_pet.controller import Motion
from ds_km_pet.input_win import keyboard_zone
from ds_km_pet.keycaps import Feedback, label_images
from ds_km_pet.skins import read_skin


def poses():
    for end, side in [(0,0), (45,0), (725,0), (725,-1), (725,1)]:
        motion = Motion(random_delay=lambda lo, hi: hi)
        for t in range(0, 1001 + end, 5):
            if end and t == 1000:
                motion.beat(t, 0)
            gaze = (0, 0)
            if side:
                x = side*(94 + t % 24)
                gaze = motion.pointer(t, (x, 0), x, 0, 226, 5)
            pose = motion.pose(t)
            face = motion.expression(t, 5, True, True)
        yield pose, gaze, face


def keystrokes():
    for key in (30,31,38,57):
        motion = Motion(random_delay=lambda lo,hi:hi)
        motion.beat(1000,keyboard_zone(key,0),key)
        pose = motion.pose(1045)
        face = motion.expression(1045,45,True,True)
        yield pose,(0,face.lean*.64),replace(face,precise=True,flash=key)


def release():
    motion = Motion(random_delay=lambda lo,hi:hi)
    for t in range(0,1177,4):
        x = 70+t%28
        gaze = motion.pointer(t,(x,0),x,0,226,4)
        if t == 1000:
            motion.beat(t,6,57)
        pose = motion.pose(t)
        face = motion.expression(t,4,True,True)
        if t in (996,1000,1024,1044,1064,1088,1176):
            yield pose,gaze,replace(face,precise=True,flash=57 if 1000<=t<1130 else None)


def sheet(rig, poses, width, dpi, background, images=None):
    scale = width * dpi / 240
    size = round(width * dpi)
    image = QImage(size * len(poses), size, QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor(background or "#fdfdff"))
    p = QPainter(image)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    if not background:
        for x in range(0, image.width(), 12):
            for y in range(x//12 % 2 * 12, size, 24):
                p.fillRect(x,y,12,12,QColor("#bfc7d2"))
    for i, args in enumerate(poses):
        p.save()
        p.translate(size*i,0)
        p.scale(scale,scale)
        rig.paint(p,*args)
        if images and args[2].flash:
            feedback = Feedback()
            feedback.images = images
            feedback.strike(0,args[2].flash,True)
            feedback.draw(p,rig.caps,45,False,width)
        p.restore()
    p.end()
    return image


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dest", type=Path)
    dest = parser.parse_args().dest
    dest.mkdir(exist_ok=True, parents=True)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication([])
    for file in ("segoeui.ttf","segoeuib.ttf","seguisym.ttf"):
        QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"])/"Fonts"/file))
    labels = label_images()
    rig = read_skin(project_root()/"assets/whale_live")[2]
    poses_to_show = list(poses())
    for width in (168,240,384):
        for dpi in (1,1.25,1.5):
            for bg in ("#202633", "#ffffff", None):
                frame = sheet(rig,poses_to_show,width,dpi,bg)
                assert frame.save(str(dest/f"pose-{width}-{dpi}-{bg or 'grid'}.png"))
            frame = sheet(rig,list(keystrokes()),width,dpi,"#e8f0ff",labels)
            assert frame.save(str(dest/f"keys-{width}-{dpi}.png"))
    frame = sheet(rig,list(release()),240,1,"#e8f0ff")
    assert frame.save(str(dest/"release.png"))
    if rig.parts:
        # Inspect the actual layer stack with both moving arms switched off.
        with patch.object(rig.parts, "arm", return_value=None):
            clean = sheet(rig,poses_to_show[:1],384,1,"#e8f0ff")
        frames = [next(keystrokes()),poses_to_show[-1],list(release())[5]]
        comparison = sheet(rig,[poses_to_show[0],*frames],384,1,"#e8f0ff",labels)
        p = QPainter(comparison)
        p.drawImage(0,0,clean)
        p.end()
        assert comparison.save(str(dest/"layers.png"))

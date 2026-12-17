"""Compare the three desk packs via the production renderer. No input devices."""
import argparse
import os
from pathlib import Path
from dataclasses import replace
from math import sin, cos
from PIL import Image
from PySide6.QtGui import QColor, QFontDatabase, QImage, QPainter
from PySide6.QtWidgets import QApplication
from ds_km_pet.app import project_root
from ds_km_pet.controller import Motion
from ds_km_pet.hairpins import EMPTY, recommended
from ds_km_pet.input_win import keyboard_zone
from ds_km_pet.keycaps import Feedback
from ds_km_pet.skins import read_skin


def record(hairpins=False):
    root = project_root()
    names = (("gpt_live", "claude_live", "kimi_music_live") if hairpins else
             ("claude_live", "gpt_live", "kimi_music_live"))
    rigs = [read_skin(root/"assets"/name)[2] for name in names]
    feedback = [Feedback(r.palette) for r in rigs]
    m = Motion(random_delay=lambda *_: 4200)
    frames = []
    keys = {6:30, 13:31, 22:38, 31:57, 78:57, 89:30, 98:38}
    for i in range(118):
        now = 50*i
        if i in keys:
            k = keys[i]
            m.beat(now, keyboard_zone(k,0), k)
            for f in feedback:
                f.strike(now,k,True)
        dx,dy = (round(97*cos((i-52)/7)),round(36*sin(i/6))) if 52<=i<79 else (500,0)
        gaze = m.pointer(now,(dx,dy),dx,dy,226,50)
        if i in (65,72):
            m.mouse(now,1 if i==65 else 3)
        pose = m.pose(now)
        face = m.expression(now,50,True,whale=True)
        if face.lean>0 and m.cursor is None:
            gaze = (0,face.lean*.64)
        image = QImage(960,320,QImage.Format_RGB32)
        image.fill(QColor("#f2f4fa"))
        p = QPainter(image)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.scale(320/240,320/240)
        for j,(rig,f) in enumerate(zip(rigs,feedback)):
            f.advance(now,False)
            pins = EMPTY
            if hairpins:
                # Show the defaults, a cross-brand pairing, then swap sides.
                main = recommended(names[j])[0]
                other = recommended(names[(j+1) % len(names)])[0]
                pins = (main, "") if i < 40 else (main, other) if i < 78 else (other, main)
            rig.paint(p,pose,gaze,replace(face,precise=True,flash=f.flash[0] if f.flash else None),
                      names[j],pins)
            f.draw(p,rig.caps,now,False,320)
            p.translate(240,0)
        p.end()
        if i==7 and not hairpins:
            assert image.save(str(root/"docs/desk-trio.png"))
        frames.append(Image.frombytes("RGB",(960,320),image.bits(),"raw","BGRX"))
    dest = root/"docs"/("hairpins_v0.4.0.gif" if hairpins else "desk-trio.gif")
    if hairpins:
        # A shared palette lets the encoder keep unchanged hair and desk regions.
        palette = frames[7].quantize(colors=256)
        frames = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    frames[0].save(dest,save_all=True,append_images=frames[1:],loop=0,duration=50,disposal=1)
    with Image.open(dest) as saved:
        print(dest,saved.n_frames)


if __name__ == "__main__":
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication([])
    for font in ("segoeui.ttf","segoeuib.ttf","seguisym.ttf"):
        QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"])/"Fonts"/font))
    parser = argparse.ArgumentParser()
    parser.add_argument("--hairpins", action="store_true", help="录制发卡换搭演示")
    record(parser.parse_args().hairpins)

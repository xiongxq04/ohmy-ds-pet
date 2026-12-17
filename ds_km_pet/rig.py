"""Data-only layered PNG rigs. All image preparation is safe off the UI thread."""
from dataclasses import dataclass
import json
from math import isfinite
from pathlib import Path

from PIL import Image
from .hairpins import EMPTY, draw_pins
from .reactions import light_keys, paint_expression
from PySide6.QtCore import QPointF, Qt, QRectF
from PySide6.QtGui import QImage, QPainter


def local_file(folder, name):
    if not isinstance(name, str) or not name.lower().endswith(".png"):
        raise ValueError("仅接受 PNG")
    relative = Path(name)
    image = (folder / relative).resolve()
    if relative.anchor or '..' in relative.parts or not image.is_relative_to(folder.resolve()):
        raise ValueError("图片路径越界")
    return image


def read_json(folder, name):
    path = folder / name
    if path.resolve().parent != folder.resolve() or path.stat().st_size > 65536:
        raise ValueError("清单路径或大小错误")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or type(data.get("schema")) is not int or data["schema"] != 1:
        raise ValueError("schema 应为 1")
    return data


def decode(path, size=None):
    with Image.open(path, formats=["PNG"]) as img:
        if max(img.size) > 4096 or (size and img.size != size) or not img.has_transparency_data:
            raise ValueError(f"画布或透明通道错误 {path.name}")
        rgba = img.convert("RGBA")
        alpha = rgba.getchannel("A")
        lo, hi = alpha.getextrema()
        if lo > 0 or hi < 128:
            raise ValueError("无有效透明区域或主体")
        box = alpha.getbbox() if size else (0, 0, *img.size)
        if size:
            rgba = rgba.crop(box)
        raw = rgba.tobytes()
        image = QImage(raw, *rgba.size, QImage.Format_RGBA8888).convertToFormat(
            QImage.Format_ARGB32_Premultiplied)
        return QPointF(*box[:2]), image


def pair(value, limits):
    if not isinstance(value, list) or len(value) != 2 or not all(
        type(v) in (float, int) and isfinite(v) and 0 <= v <= bound
        for v, bound in zip(value, limits)
    ):
        raise ValueError("无效锚点或范围")
    return tuple(value)


@dataclass
class Rig:
    size: tuple
    pivot: tuple
    center: tuple
    travel: tuple
    layers: dict

    def paint(self, p, pose, gaze, face, skin_id="", pins=EMPTY):
        def layer(name, dy=0):
            pos, image = self.layers[name]
            p.drawImage(pos + QPointF(0, dy), image)

        p.save()
        w, h = self.size
        scale = 226 / max(w, h)
        origin = (120 - w*scale/2, 234 - h*scale)
        p.translate(*origin)
        p.scale(scale, scale)
        lift = -face.lift / scale
        layer("body", lift/2)
        p.save()
        x, y = self.pivot
        p.translate(x, y + lift)
        p.rotate(face.tilt)
        p.translate(-x, -y)
        layer("head")
        p.save()
        if face.mood == "wink":
            p.setClipRect(QRectF(w/2, 0, w/2, h))
        layer("eyes_" + face.lids)
        if face.lids == "open":
            pos, mask = self.layers["eye_mask"]
            pupil_pos, pupils = self.layers["pupils"]
            eyes = QImage(mask.size(), QImage.Format_ARGB32_Premultiplied)
            eyes.fill(0)
            q = QPainter(eyes)
            q.setRenderHint(QPainter.SmoothPixmapTransform)
            shift = QPointF(gaze[0]*self.travel[0], gaze[1]*self.travel[1])
            q.drawImage(pupil_pos - pos + shift, pupils)
            q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
            q.drawImage(0, 0, mask)
            q.end()
            p.drawImage(pos, eyes)
        p.restore()
        if face.smile and "smile" in self.layers:
            layer("smile")
        if face.mood == "wink":
            p.save()
            p.setClipRect(QRectF(0, 0, w/2, h))
            layer("eyes_closed")
            p.restore()
        draw_pins(p, skin_id, pins, origin, scale)
        paint_expression(p, face, self.center, w*.12, bool(pins[0]))
        p.restore()
        layer("desk")
        light_keys(p, pose, (w*.354,w*.632), h*.87, w*.055, h*.028, face.fast or bool(face.mouse))
        for side, depth in zip(("left", "right"), pose):
            start, _ = self.layers[side + "0"]
            end, _ = self.layers[side + "1"]
            index = 1 if depth > .82 else 2 if depth > .25 else 0
            pos, image = self.layers[side + str(index)]
            offset = (1-depth) * (2 if face.fast else 1 if face.typing == "hover" else 0)
            if side == "right" and face.mouse:
                depth = max(depth, .94)
            target = start + (end-start)*depth - QPointF(0, offset/scale)
            p.drawImage(target, image)
        layer("front")
        p.restore()


def load_rig(folder, size, source=None):
    path = folder / "rig.json"
    if not path.exists():
        return None
    data = read_json(folder, "rig.json")
    if data.get("enabled") is False:
        return None
    if data.get("canvas") != list(size):
        raise ValueError("分层画布与主图不匹配")
    if data.get("template") == "desk":
        from .portrait import Portrait
        return Portrait(folder, source, data)
    if data.get("template") == "whale":
        from .whale import Whale, head_paths, eyelid_paths
        from .whale_parts import read_parts
        from .keycaps import layout
        if size != Whale.size or source is None:
            raise ValueError("大飞鱼画布尺寸错误")

        def optional(name, parse):
            try:
                return parse(read_json(folder, name))
            except (ValueError, OSError, KeyError, TypeError, RecursionError):
                return None

        head = optional("head.json",head_paths)
        parts = optional("parts.json", lambda d: read_parts(folder, d)) if head else None
        return Whale(source, head, optional("keyboard.json",layout),
                     optional("lids.json",eyelid_paths), parts)
    head = data["head"]
    files = {k: data[k] for k in ("body", "desk", "front")}
    files["head"] = head["image"]
    for k in ("eyes_open", "pupils", "eye_mask", "eyes_half", "eyes_closed"):
        files[k] = head[k]
    for side in ("left", "right"):
        poses = data["hands"][side]
        if not isinstance(poses, list) or len(poses) != 3:
            raise ValueError("每只手需要三个姿态")
        files.update({side + str(i): name for i, name in enumerate(poses)})
    if "smile" in data:
        files["smile"] = data["smile"]
    layers = {}
    total = 0
    for name, filename in files.items():
        layers[name] = decode(local_file(folder, filename), size)
        total += layers[name][1].sizeInBytes()
        if total > 128 * 1024**2:
            raise ValueError("分层资源超出 128 MiB")
    return Rig(size, pair(head["pivot"], size), pair(head["eye_center"], size),
               pair(head["travel"], (size[0]/8, size[1]/8)), layers)

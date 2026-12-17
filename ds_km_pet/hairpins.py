"""Two independent hair clips in the pet's 240-unit rest pose."""
from functools import lru_cache
from math import hypot

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QImage

BRANDS = {"gpt": "GPT", "claude": "Claude", "kimi": "Kimi"}
EMPTY = ("", "")
# Left and right centres are measured from the viewer's side. The bar points
# towards the parting. Keep the logo readable by using separate right artwork.
FITTINGS = {
    "whale_live": ((82, 85), (149, 85), 55),
    "kimi_music_live": ((78, 80), (147, 80), 55),
    "gpt_live": ((81, 84), (145, 81), 55),
    "claude_live": ((81, 75), (134, 74), 53),
    "kimi_live": ((80, 72), (143, 69), 55),
    "whale": ((79, 76), (150, 77), 55),
    "blackcat": ((93, 60), (156, 65), 53),
    "bluebird": ((89, 68), (151, 68), 51),
    "fox": ((78, 71), (142, 71), 53),
    "green": ((78, 71), (143, 73), 53),
    "kimi_v2": ((78, 74), (145, 73), 55),
    "zhipu_v2": ((86, 72), (148, 73), 52),
    "gpt_v2": ((83, 78), (145, 77), 53),
    "claude_v2": ((80, 66), (136, 65), 53),
}


def recommended(skin_id):
    if skin_id in ("kimi_music_live", "kimi_v2"):
        return ("kimi", "")
    if skin_id in ("gpt_live", "gpt_v2", "claude_live", "claude_v2"):
        return (skin_id.split("_")[0], "")
    return EMPTY


def valid_pair(value):
    return (isinstance(value, (tuple, list)) and len(value) == 2 and
            all(isinstance(v, str) and (not v or v in BRANDS) for v in value))


@lru_cache(maxsize=6)
def artwork(brand, side):
    from .app import project_root
    if brand not in BRANDS or side not in (0, 1):
        raise ValueError("未知发卡")
    suffix = ("left", "right")[side]
    return QImage(str(project_root() / "accessories" / f"{brand}-{suffix}.png"))


@lru_cache(maxsize=36)
def scaled(brand, side, pixels):
    return artwork(brand, side).scaledToWidth(pixels, Qt.SmoothTransformation)


def draw_pins(p, skin_id, pins, origin=(0, 0), scale=1):
    if pins == EMPTY:
        return
    # Undo only the rest-pose mapping, retaining the head's lift and rotation.
    p.save()
    p.scale(1 / scale, 1 / scale)
    p.translate(-origin[0], -origin[1])
    left, right, width = FITTINGS.get(skin_id, ((80, 72), (160, 72), 52))
    t = p.deviceTransform()
    # Supersample once per size to preserve fine lines through head rotation.
    pixels = min(768, max(1, round(1.6 * width * hypot(t.m11(), t.m12()))))
    height = width * 464 / 768
    for side, brand in enumerate(pins):
        if not brand:
            continue
        x, y = (left, right)[side]
        p.save()
        p.translate(x, y)
        p.rotate(18 if side else -18)
        p.drawImage(QRectF(-width/2, -height/2, width, height), scaled(brand, side, pixels))
        p.restore()
    p.restore()

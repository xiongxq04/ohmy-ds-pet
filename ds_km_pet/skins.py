"""Validated snapshots of data-only packs and a serialized background scanner."""
from dataclasses import dataclass, field
from pathlib import Path
import os
import stat
import re
from time import sleep

from PIL import Image
from PySide6.QtCore import QObject, QThreadPool, Signal
from PySide6.QtGui import QImage, QPainter

from .rig import decode, load_rig, local_file, read_json

INVALID = (ValueError, OSError, SyntaxError, KeyError, TypeError, IndexError, RuntimeError,
           OverflowError, Image.DecompressionBombError, Image.DecompressionBombWarning)

# The original illustration files and their manifests stay byte-for-byte intact.
ORIGINAL_IDS = {"fox": "claude", "green": "gpt", "blackcat": "kimi", "bluebird": "zhipu"}


@dataclass(frozen=True)
class Skin:
    id: str
    label: str
    order: int
    image: Path
    accent: str
    interactive: bool
    revision: tuple
    warning: str = ""
    thumbnail: QImage | None = field(default=None, compare=False, repr=False)

    @property
    def title(self):
        mode = "素材异常 · 静态" if self.warning else "互动" if self.interactive else "静态"
        return f"{self.label} 〔{mode}〕"


def fingerprint(folder):
    root = folder.resolve()
    if folder.is_symlink() or root.parent != folder.parent.resolve():
        raise ValueError("目录越界")
    stamps = []
    for p in sorted(folder.rglob("*")):
        if p.suffix.lower() in (".png", ".json"):
            if not p.resolve().is_relative_to(root):
                raise ValueError("文件路径越界")
            s = p.stat()
            stamps.append((p.relative_to(folder), s.st_size, s.st_mtime_ns))
    return tuple(stamps)


def desk_thumbnail(rig):
    # The original illustration may show a viewer-facing keyboard.
    from .controller import Expression
    image = QImage(132,132,QImage.Format_ARGB32_Premultiplied)
    image.fill(0)
    p = QPainter(image)
    try:
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.scale(132/240,132/240)
        rig.paint(p,(0,0),(0,0),Expression())
    finally:
        p.end()
    return image


def read_skin(folder, stamp=None):
    stamp = fingerprint(folder) if stamp is None else stamp
    data = read_json(folder, "manifest.json")
    if data.get("kind") != "static":
        raise ValueError("仅支持 static 主图")
    for field in ("name", "title", "accent", "image"):
        if not isinstance(data.get(field), str) or not data[field].strip():
            raise ValueError(f"缺少 {field}")
    if (data.get("id") not in (folder.name, ORIGINAL_IDS.get(folder.name,folder.name))
            or type(data.get("order")) is not int):
        raise ValueError("目录标识或顺序错误")
    if not re.fullmatch("#[0-9a-fA-F]{6}", data["accent"]) or data.get("anchor") != [0.5, 1]:
        raise ValueError("颜色或锚点错误")
    path = local_file(folder, data["image"])
    _, source = decode(path)
    warning = ""
    try:
        rig = load_rig(folder, (source.width(), source.height()), source)
    except INVALID as exc:
        warning = f"BAD_RIG {exc}"
        rig = None
    if stamp != fingerprint(folder):
        raise ValueError("正在更新")
    skin = Skin(folder.name, f"{data['name']} · {data['title']}", data['order'],
                path, data['accent'], rig is not None, stamp, warning,
                desk_thumbnail(rig) if getattr(rig, "desk_motion", False) else None)
    return skin, source, rig


def scan(root, previous=(), target=None, force=False, settle=False):
    old = {s.id: s for s in previous}
    folders = sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))
    skins, errors, prepared = [], {}, None
    changed = {}
    for folder in folders:
        key = folder.name
        try:
            stamp = fingerprint(folder)
            if not force and key in old and old[key].revision == stamp and not old[key].warning:
                skins.append(old[key])
            else:
                changed[folder] = stamp
        except INVALID as exc:
            errors[key] = str(exc)
    if settle and changed:
        sleep(.2)
    for folder, stamp in changed.items():
        key = folder.name
        try:
            if settle and stamp != fingerprint(folder):
                raise ValueError("正在更新")
            skin, source, rig = read_skin(folder, stamp)
            if skin.warning:
                errors[key] = skin.warning
            if key == target:
                prepared = (skin, source, rig)
            skins.append(skin)
            del source, rig
        except INVALID as exc:
            errors[key] = str(exc)
    return sorted(skins, key=lambda s: (s.order, s.id)), errors, prepared


def catalog(root):
    try:
        skins, errors, _ = scan(root)
        return skins, errors
    except OSError as exc:
        return [], {str(root): str(exc)}


def unchanged(root, skins):
    """Fast, metadata-only negative check. Do not hold Windows directory handles."""
    pending = {skin.id: skin for skin in skins}
    with os.scandir(root) as folders:
        for folder in folders:
            if folder.name.startswith(".") or not folder.is_dir():
                continue
            skin = pending.pop(folder.name, None)
            if not skin or skin.warning or is_link(folder):
                return False
            files = {str(k): (size, stamp) for k, size, stamp in skin.revision}
            directories = [""]
            while directories:
                prefix = directories.pop()
                with os.scandir(os.path.join(folder.path, prefix)) as items:
                    for item in items:
                        if is_link(item):
                            return False
                        name = os.path.join(prefix, item.name)
                        if item.is_dir():
                            directories.append(name)
                        elif name.lower().endswith((".json", ".png")):
                            st = item.stat()
                            if files.pop(name, None) != (st.st_size, st.st_mtime_ns):
                                return False
            if files:
                return False
    return not pending


def is_link(item):
    return item.is_symlink() or (os.name == "nt" and
            bool(item.stat(follow_symlinks=False).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT))


class Watcher(QObject):
    ready = Signal(int, object)

    def __init__(self, root, parent):
        super().__init__(parent)
        self.root = root
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.ticket = 0
        self.busy = False

    def request(self, skins, target, force=False, select=False):
        if self.busy and not (select or force):
            return
        self.ticket += 1
        ticket = self.ticket
        self.busy = True

        def work():
            try:
                if select:
                    result = (None, {}, read_skin(self.root / target))
                elif not force and unchanged(self.root, skins):
                    result = (skins, {}, None)
                else:
                    result = scan(self.root, skins, target, force, settle=True)
            except INVALID as exc:
                result = str(exc)
            self.ready.emit(ticket, result)

        self.pool.start(work)

    def stop(self):
        self.ticket += 1
        self.pool.clear()
        self.pool.waitForDone()

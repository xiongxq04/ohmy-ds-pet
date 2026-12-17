"""Only explicit preferences are persisted. No pointer positions or input records."""
import json
import os
from pathlib import Path
from time import time_ns

from PySide6.QtCore import QPoint, QSettings
from PySide6.QtWidgets import QApplication
from .hairpins import valid_pair


class Settings:
    names = dict(keyboard="keyboard_enabled", pointer="gaze_enabled", top="always_on_top",
                 through="click_through", skin="skin_id", speech="speech_enabled",
                 bubbles="bubbles_enabled", fixed="position_locked", welcome="introduced",
                 quiet="reduced_motion", paused="paused", decor="ribbon", buttons_link="mouse_clicks",
                 zones="keyboard_regions", clack="typing_sound", avoid="hide_fullscreen",
                 precise="whale_precise", rebound="whale_head_rebound")

    def __init__(self, directory=None):
        directory = directory or Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ds-KM-pet"
        self.path = directory / "settings.json"
        self.data = {"schema": 1}
        self.error = ""
        try:
            if self.path.exists():
                raw = json.loads(self.path.read_text(encoding="utf-8-sig"))
                if not isinstance(raw, dict) or raw.get("schema") != 1:
                    raise ValueError("配置版本异常")
                scale = raw.get("scale", 1)
                if type(scale) not in (int, float) or not .7 <= scale <= 1.6:
                    raise ValueError("缩放值异常")
                pos = raw.get("bottom_center")
                if pos is not None and not (isinstance(pos, list) and len(pos) == 2 and
                        all(type(x) in (int, float) and 0 <= x <= 1 for x in pos)):
                    raise ValueError("位置异常")
                for key in self.names.values():
                    if key in raw and type(raw[key]) is not (str if key == "skin_id" else bool):
                        raise ValueError("开关异常")
                self.data.update({k: raw[k] for k in (*self.names.values(), "screen", "scale",
                                                       "bottom_center") if k in raw})
                pins = raw.get("hairpins")
                if isinstance(pins, dict):
                    self.data["hairpins"] = {k: tuple(v) for k, v in pins.items() if valid_pair(v)}
            elif (directory / "desktop.ini").exists():
                old = QSettings(str(directory / "desktop.ini"), QSettings.IniFormat)
                for k in ("skin", "top", "pointer", "keyboard"):
                    if old.contains(k):
                        self.set(k, old.value(k, type=str if k == "skin" else bool))
                self.set("width", old.value("width", 240, type=int))
        except (ValueError, TypeError, RecursionError):
            try:
                self.path.rename(directory / f"settings.{time_ns()}.bad")
            except OSError as exc:
                self.error = str(exc)
        except OSError as exc:
            self.error = str(exc)

    def get(self, key, default, width):
        if key == "width":
            return round(240 * self.data.get("scale", 1))
        if key == "hairpins":
            return self.data.get(key, default)
        if key == "pos":
            coords = self.data.get("bottom_center")
            for screen in QApplication.screens():
                if coords and screen.name() == self.data.get("screen"):
                    area = screen.availableGeometry()
                    return area.topLeft() + QPoint(round(coords[0]*area.width()-width/2),
                                                   round(coords[1]*area.height()-width))
            return default
        return self.data.get(self.names[key], default)

    def set(self, key, value, window=None):
        if key == "hairpins":
            self.data[key] = dict(value)
        elif key == "width":
            self.data["scale"] = min(1.6, max(.7, value/240))
        elif key == "pos":
            screen = window.screen()
            area = screen.availableGeometry()
            point = value - area.topLeft()
            self.data["screen"] = screen.name()
            self.data["bottom_center"] = [max(0, min(1, x)) for x in (
                (point.x()+window.width()/2)/area.width(), (point.y()+window.height())/area.height())]
        else:
            self.data[self.names[key]] = value

    def sync(self):
        temp = self.path.with_suffix(f".{os.getpid()}.tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf8")
            temp.replace(self.path)
            self.error = ""
        except OSError as exc:
            self.error = str(exc)

"""Run with python -m tools.benchmark. Synthetic events only."""
from argparse import Namespace
import json
from .reports import new_report
from time import perf_counter
import platform
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from ds_km_pet.app import project_root
from ds_km_pet.qt_window import PetWindow
from ds_km_pet.skins import catalog


class Sample(PetWindow):
    start = None

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.start is not None and any(self.pose):
            latency.append((perf_counter()-self.start)*1000)
            self.start = None


def pulse():
    global count
    if count == 100:
        data = dict(platform=platform.platform(), backend=app.platformName(), skin=w.skin.id,
                    resolution=app.primaryScreen().size().toTuple(), scale=w.devicePixelRatioF(),
                    refresh_hz=app.primaryScreen().refreshRate(), pulses=count, missed=count-len(latency),
                    p95_ms=round(sorted(latency)[94], 2) if len(latency)>=95 else None,
                    max_ms=round(max(latency), 2) if latency else None)
        print(data)
        (results / "metrics.json").write_text(json.dumps(data, indent=2), encoding="utf8")
        w.close()
        return
    count += 1
    w.start = perf_counter()
    w.beat()
    QTimer.singleShot(1500, pulse)


if __name__ == "__main__":
    results = new_report()
    count, latency = 0, []
    app = QApplication([])
    root = project_root() / "assets"
    w = Sample(root, catalog(root)[0], Namespace(skin="kimi_live", demo=False, smoke_test=True))
    w.show()
    w.reset_motion()
    QTimer.singleShot(500, pulse)
    code = app.exec()
    if code or len(latency) != 100 or sorted(latency)[94] > 50 or not (results / "metrics.json").exists():
        raise SystemExit("P01 failed: require 100 paints and p95 <= 50 ms")

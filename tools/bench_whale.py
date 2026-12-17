"""Measure synthetic packet to corresponding Qt paint. No input subscription."""
import os
from argparse import Namespace
import json
from itertools import cycle
from pathlib import Path
from time import perf_counter

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QFontDatabase
from ds_km_pet.app import project_root
from ds_km_pet.input_win import Packet, Receiver
from ds_km_pet.qt_window import PetWindow
from ds_km_pet.skins import catalog
from .reports import new_report


class Sample(PetWindow):
    started = None
    expected = None

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.started is not None and self.face.flash == self.expected:
            latency.append(1000*(perf_counter()-self.started))
            self.started = None


def pulse():
    global count
    if count >= 100:
        timer.stop()
        app.quit()
        return
    packet = Packet()
    packet.header.kind, packet.scan = 1, next(samples)
    count += 1
    w.expected = packet.scan
    w.started = perf_counter()
    receiver.accept(packet)
    packet.flags = 1
    receiver.accept(packet)


if __name__ == "__main__":
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication([])
    for name in ("segoeui.ttf","segoeuib.ttf","seguisym.ttf"):
        QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"])/"Fonts"/name))
    root = project_root()/"assets"
    w = Sample(root,catalog(root)[0],Namespace(demo=False,smoke_test=True,skin="whale_live"))
    w.show()
    w.typing_mode(2)
    w.option("key_labels",True)
    receiver = Receiver()
    receiver.supported_layout = lambda: True
    receiver.target.connect(w.beat)
    # Feed test data directly. Never call Receiver.enable or register a keyboard.
    receiver.active = receiver.zoned = receiver.precise = True
    samples = cycle((30,31,38,57,28,14,16,2))
    latency, count = [], 0
    timer = QTimer()
    timer.setTimerType(Qt.PreciseTimer)
    timer.timeout.connect(pulse)
    timer.start(125)
    app.exec()
    receiver.active = False
    receiver.shutdown()
    w.close()
    data = dict(profile="whale_live synthetic to paint, precise + labels, 125ms",
                drawn=len(latency), p95_ms=round(sorted(latency)[94],3) if len(latency)>=95 else None,
                max_ms=round(max(latency,default=0),3))
    print(data)
    (new_report()/"paint.json").write_text(json.dumps(data,indent=2),encoding="utf8")
    if len(latency)!=100 or data["p95_ms"]>3:
        raise SystemExit("Paint budget exceeded")

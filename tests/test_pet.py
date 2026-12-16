from argparse import Namespace
import json
from math import hypot
import shutil

import pytest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QPoint
from PySide6.QtTest import QTest

from ds_km_pet.app import project_root
from ds_km_pet.controller import Motion
from ds_km_pet.input_win import Packet, Receiver
from ds_km_pet.qt_window import PetWindow
from ds_km_pet.skins import catalog

ROOT = project_root() / "assets"


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("times, expected", [
    ([0, 100, 200], [200, 100]), ([0, 10], [0, None]), ([0, 30], [0, 80]),
    ([0, 15, 65, 80], [0, 80]),
])
def test_beat(times, expected):
    motion = Motion()
    for t in times:
        motion.beat(t)
    motion.tick(max(80, times[-1]))
    assert motion.started == expected
    assert motion.pose(500) == (0, 0)


def test_pose():
    m = Motion()
    m.beat(0)
    assert m.pose(45) == (1, 0)
    m.beat(80)
    assert min(m.pose(90)) > 0
    assert 0.99 < hypot(*m.look(10000, -5000, 240, 500)) <= 1


def test_catalog(tmp_path):
    shutil.copytree(ROOT/"whale", tmp_path/"whale")
    assert len(catalog(tmp_path)[0]) == 1
    path = tmp_path/"whale"/"manifest.json"
    data = json.loads(path.read_text(encoding="utf8"))
    data["image"] = "../outside.png"
    path.write_text(json.dumps(data))
    assert "越界" in catalog(tmp_path)[1]["whale"]
    path.write_text("{")
    assert not catalog(tmp_path)[0]


def test_repeat_filter(app):
    receiver = Receiver()
    assert not receiver.active
    beats = []
    receiver.pulse.connect(lambda: beats.append(True))
    p = Packet()
    p.header.kind = 1
    p.scan = 2
    receiver.accept(p)
    assert not beats
    receiver.active = True  # exercise deduplication without system registration
    receiver.accept(p)
    receiver.accept(p)
    assert len(beats) == 1
    p.flags = 1
    receiver.accept(p)
    p.flags = 0
    receiver.accept(p)
    assert len(beats) == 2
    receiver.active = False
    receiver.shutdown()


def test_window(app):
    skins, errors = catalog(ROOT)
    assert len(skins) >= 5 and not errors
    w = PetWindow(ROOT, skins, Namespace(demo=False, smoke_test=True, skin=None))
    w.show()
    QTest.qWait(80)
    assert w.isVisible() and w.receiver is None
    for skin in skins:
        w.change(skin)
        still = w.grab().toImage()
        assert still.pixelColor(0, 0).alpha() == 0
        QTest.mouseClick(w, Qt.LeftButton, pos=QPoint(120, 120))
        QTest.qWait(40)
        assert w.grab().toImage() != still
        w.paused = True
        w.reset_motion()
        w.beat()
        assert not w.timer.isActive() and w.motion.last is None
        w.paused = False
        w.reset_motion()
    w.close()
    assert not w.isVisible()

from argparse import Namespace
import json
import shutil
from time import monotonic, sleep

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from ds_km_pet.app import project_root
from ds_km_pet.qt_window import PetWindow
from ds_km_pet.settings import Settings
from ds_km_pet.skins import catalog, read_skin

ROOT = project_root() / "assets"


def until(done, timeout=4):
    deadline = monotonic() + timeout
    while not done():
        QApplication.processEvents()
        sleep(.01)
        assert monotonic() < deadline, "Qt timeout"


@pytest.fixture
def window(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    root = tmp_path / "临时 皮肤"
    for name in ("whale", "kimi_live"):
        shutil.copytree(ROOT/name, root/name)
    w = PetWindow(root, catalog(root)[0], Namespace(demo=False, skin=None, smoke_test=False))
    w.show()
    w.reset_motion()
    w.poll.stop()
    assert not w.key_enabled and not w.pointer and not w.receiver.active
    assert w.windowFlags() & Qt.WindowDoesNotAcceptFocus
    yield w
    w.close()
    assert not w.receiver.active and not w.receiver.subscribed
    app.processEvents()


def poll(w, force=False):
    w.refresh(force)
    until(lambda: not w.watcher.busy)


def test_hotplug(window):
    w = window
    anchor = w.pos()
    original = w.source.cacheKey()
    a = w.root / "whale"
    for path in (a/"manifest.json", w.skin.image):
        data = path.read_bytes()
        path.write_bytes(b"{")
        poll(w)
        assert w.skin.id == "whale" and w.source.cacheKey() == original
        path.unlink()
        poll(w)
        assert w.skin.id == "whale" and "whale" in w.errors
        path.write_bytes(data)
        poll(w)
        assert w.source.cacheKey() != original and not w.errors
        original = w.source.cacheKey()
    tmp = w.root.with_name("other")
    w.root.rename(tmp)
    poll(w)
    poll(w)
    assert w.skin.id == "whale"
    tmp.rename(w.root)
    a.rename(tmp)
    poll(w)
    assert w.skin.id == "whale"
    poll(w)
    assert w.skin.id == "kimi_live" and w.pos() == anchor
    part = w.root / "kimi_live/parts/left0.png"
    data = part.read_bytes()
    part.unlink()
    old = w.rig
    poll(w)
    assert w.rig is old and "kimi_live" in w.errors
    part.write_bytes(data)
    poll(w)
    assert w.rig is not old and not w.errors
    w.paused = True
    (w.root / "kimi_live").rename(w.root.with_name("backup"))
    poll(w)
    poll(w)
    assert not w.skin and not w.timer.isActive()
    tmp.rename(a)
    poll(w)
    assert w.skin.id == "whale" and w.paused and not w.timer.isActive()


def test_user_selection_and_timer(window):
    w = window
    start = monotonic()
    shutil.copytree(ROOT/"kimi_v2", w.root/"kimi_v2")
    w.poll.start(1000)
    until(lambda: len(w.skins) == 3, 2)
    assert monotonic()-start < 2
    w.poll.stop()
    for s in (w.skins[1], w.skins[2], w.skins[0], w.skins[1]):
        w.choose(s)
    until(lambda: not w.watcher.busy)
    assert w.skin.id == "kimi_live"
    assert Settings(w.settings.path.parent).get("skin", None, 240) == w.skin.id
    w.pointer = True
    w.reset_motion()
    w.frame()
    w.beat()
    assert w.motion.last is not None
    for obj, prop in [(w,"dragged"), (w,"menu_open"), (w,"paused"),
                      (w.receiver,"locked"), (w.receiver,"suspended")]:
        setattr(obj, prop, True)
        w.reset_motion()
        w.beat()
        assert not w.timer.isActive() and w.motion.last is None
        setattr(obj, prop, False)
        w.reset_motion()
        assert w.motion.pending is None
    w.hide()
    w.reset_motion()
    w.beat()
    assert w.motion.last is None and not w.timer.isActive()


def test_invalid_settings(tmp_path):
    f = tmp_path/"settings.json"
    f.write_text('{"keyboard_enabled":true,')
    settings = Settings(tmp_path)
    assert not settings.get("keyboard", False, 240)
    assert list(tmp_path.glob("settings.*.bad"))
    settings.set("width",300)
    settings.sync()
    assert Settings(tmp_path).get("width",240,240) == 300
    settings.path = f / "bad"
    settings.sync()
    assert settings.error and json.loads(f.read_text())["scale"] == 1.25


def test_layer_integrity(tmp_path):
    folder = tmp_path / "kimi_live"
    shutil.copytree(ROOT/"kimi_live",folder)
    path = folder / "rig.json"
    data = json.loads(path.read_text())
    for invalid in ({"canvas":[1,1]}, {"hands":None}, {"body":"../body.png"},
                    {"head":{**data["head"],"travel":[2000,0]}}):
        path.write_text(json.dumps({**data,**invalid}))
        skins, errors = catalog(tmp_path)
        assert not skins[0].interactive and "BAD_RIG" in errors[folder.name]
    path.write_text('{"schema":1,"enabled":false}')
    assert not read_skin(folder)[0].interactive


def test_rendering(window):
    w = window
    w.change(w.skins[1])
    w.timer.stop()
    a = w.grab().toImage()
    w.pose = (1.,0.)
    b = w.grab().toImage()
    w.gaze = (1.,0.)
    c = w.grab().toImage()
    assert a != b and b != c
    for y, im1, im2 in ((.42,a,b),(.74,b,c)):
        assert im1.copy(0,round(y*a.height()),a.width(),round(.12*a.height())) == im2.copy(
            0,round(y*a.height()),a.width(),round(.12*a.height()))
    assert not w.receiver.active



def test_stale_load_cannot_revert_selection(window):
    old = read_skin(window.root / "whale")
    latest = read_skin(window.root / "kimi_live")
    window.watcher.ticket += 2
    ticket = window.watcher.ticket
    window.persist_choice = True
    window.loaded(ticket, (None, {}, latest))
    window.loaded(ticket - 1, (None, {}, old))
    assert window.skin.id == "kimi_live"
    assert Settings(window.settings.path.parent).get("skin", None, 240) == "kimi_live"


@pytest.mark.parametrize("fault", ["schema", "oversized", "opaque"])
def test_invalid_skin_isolated(window, fault):
    from PIL import Image

    folder = window.root / "whale"
    if fault == "schema":
        path = folder / "manifest.json"
        data = json.loads(path.read_text(encoding="utf8"))
        path.write_text(json.dumps({**data, "schema": 2}), encoding="utf8")
    elif fault == "oversized":
        Image.new("RGBA", (4097, 2)).save(window.skin.image)
    else:
        Image.new("RGB", (8, 8)).save(window.skin.image)
    original = window.source.cacheKey()
    poll(window)
    assert "whale" in window.errors
    assert window.source.cacheKey() == original
    assert [s.id for s in window.skins] == ["kimi_live"]
    assert not window.settings.path.exists()


def test_missing_screen_and_no_tray(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QSystemTrayIcon, QMenu

    app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    folder = tmp_path / "ds-KM-pet"
    folder.mkdir()
    data = dict(schema=1, screen="removed-monitor", bottom_center=[0.8, 0.5], click_through=True)
    (folder / "settings.json").write_text(json.dumps(data))
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", lambda: False)
    menu_state = {}

    class InspectMenu(QMenu):
        def exec(self, point):
            menu_state.update({a.text(): a.isEnabled() for a in self.actions()})

    monkeypatch.setattr("ds_km_pet.qt_window.QMenu", InspectMenu)
    w = PetWindow(ROOT, catalog(ROOT)[0], Namespace(demo=False, skin=None, smoke_test=False))
    try:
        w.show()
        app.processEvents()
        assert w.isVisible() and not w.tray
        assert app.primaryScreen().availableGeometry().contains(w.geometry().center())
        assert not w.windowFlags() & Qt.WindowTransparentForInput
        w.menu(w.pos())
        assert not menu_state["鼠标穿透"] and not menu_state["隐藏"] and menu_state["退出"]
    finally:
        w.close()

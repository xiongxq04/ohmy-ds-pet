"""Exercise the same Qt controls with no real input subscription or audio output."""
from argparse import Namespace
import json
import wave
import pytest
from PySide6.QtCore import Qt, QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from ds_km_pet.app import project_root
from ds_km_pet.companion import clock
from ds_km_pet.controller import Motion, Expression
from ds_km_pet.instance import Instance
from ds_km_pet.qt_window import PetWindow
from ds_km_pet.skins import catalog
from ds_km_pet.settings import Settings

ROOT = project_root()/"assets"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def pet(app,tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", lambda:False)
    w = PetWindow(ROOT,catalog(ROOT)[0],Namespace(demo=False,smoke_test=False,skin=None))
    monkeypatch.setattr(w.receiver,"enable",lambda on:setattr(w.receiver,"active",on))
    w.show()
    w.reset_motion()
    w.start_controls()
    w.poll.stop()
    yield w
    w.close()
    app.processEvents()


def test_welcome_and_reopen(pet):
    w = pet
    assert w.skin.id == "whale_live" and w.pointer and not w.key_enabled
    assert w.panel.isVisible() and not w.receiver.active
    QTest.qWait(620)
    assert w.motion.last is not None and w.last_key < 0
    assert "已收到" not in w.signal_state("keyboard")
    w.panel.done.click()
    assert not w.panel.isVisible() and w.isVisible()
    assert Settings(w.settings.path.parent).get("welcome",False,240)
    w.open_panel()
    w.panel.switches["keyboard"].click()
    assert w.receiver.active
    w.receiver.pulse.emit(-1)
    assert "已收到" in w.signal_state("keyboard")
    w.panel.pause.click()
    assert w.paused and not w.receiver.active and not w.timer.isActive()
    w.panel.pause.click()
    assert w.receiver.active and w.motion.pending is None
    w.change(next(s for s in w.skins if s.id=="whale"))
    assert not w.receiver.active and "静态" in w.signal_state("keyboard")
    w.change(next(s for s in w.skins if s.id=="kimi_live"))
    assert w.receiver.active
    w.panel.exit.click()
    assert not w.receiver.active and not w.panel.isVisible() and not w.isVisible()


def test_motion_art(pet):
    w = pet
    for name in ("whale_live","kimi_live"):
        w.change(next(s for s in w.skins if s.id==name))
        frames = []
        for mood in ("idle","pet","wink","stars","cool","shy","focus","sleep"):
            m = Motion()
            m.react(0,mood)
            w.face = m.expression(10,10,False)
            snap = w.grab().toImage()
            assert all(frame != snap for frame in frames)
            frames.append(snap)
        w.face = Expression(mouse=1)
        assert w.grab().toImage() != frames[0]
        w.face = Expression()
        w.pose = (1,0)
        assert w.grab().toImage() != frames[0]
        w.pose = (0,0)
        w.gaze = (1,0)
        assert w.grab().toImage() != frames[0]


def test_hover_and_head_press(pet,monkeypatch):
    w = pet
    w.panel.close()
    monkeypatch.setattr(w,"underMouse",lambda:True)
    w.hover_at = clock()-500
    w.check_hover()
    assert w.bar.isVisible()
    QTest.mousePress(w,Qt.LeftButton,pos=QPoint(110,80))
    w.pressed_at = clock()-540
    w.check_hover()
    assert w.petted and w.face.mood=="pet" and w.bubble.isVisible()
    QTest.mouseRelease(w,Qt.LeftButton,pos=QPoint(110,80))
    assert w.face.mood=="pet" and w.line == 2
    w.toggle_pause()
    assert not w.bubble.isVisible()


@pytest.mark.parametrize("skin", ["whale_live", "kimi_live"])
def test_local_gaze_and_idle_timer(pet, monkeypatch, skin):
    w = pet
    w.panel.close()
    w.change(next(s for s in w.skins if s.id == skin))
    point = w.mapToGlobal(QPoint(-450, 120))
    monkeypatch.setattr("ds_km_pet.qt_window.QCursor", Namespace(pos=lambda: point))
    w.frame()
    assert w.gaze == (0, 0) and w.last_mouse < 0 and w.timer.interval() == 50
    point = w.mapToGlobal(QPoint(190, 120))
    w.last_frame -= 50
    w.frame()
    assert w.gaze[0] > 0 and "靠近" in w.signal_state("pointer")
    assert w.timer.interval() == 16
    received = w.last_mouse
    point = w.mapToGlobal(QPoint(1000, 120))
    w.last_frame -= 500
    w.frame()
    assert w.gaze == (0, 0) and w.timer.interval() == 50 and w.last_mouse == received
    w.beat()
    assert any(w.pose) and w.timer.interval() == 16


def test_click_opt_in_and_persistence(pet,monkeypatch):
    w = pet
    changes = []
    def subscribe(on):
        changes.append(on)
        w.receiver.mouse_active = on
    monkeypatch.setattr(w.receiver, "enable_mouse", subscribe)
    point = w.mapToGlobal(QPoint(-450, 120))
    monkeypatch.setattr("ds_km_pet.qt_window.QCursor", Namespace(pos=lambda: point))
    w.frame()
    assert not changes
    w.option("buttons_link",True)
    w.frame()
    assert not changes
    point = w.mapToGlobal(QPoint(190, 120))
    w.frame()
    assert changes == [True]
    w.receiver.button.emit(1)
    assert w.face.mouse == 1
    point = w.mapToGlobal(QPoint(-450, 120))
    w.receiver.button.emit(2)
    assert w.face.mouse == 1
    w.frame()
    assert changes == [True, False]
    w.toggle_pause()
    w.frame()
    assert w.face.mouse == 0
    data = json.loads(w.settings.path.read_text())
    assert data["mouse_clicks"] and data["paused"]
    assert not any(k in data for k in ("cursor","buttons","keys","streak","line","last_key"))


def test_control_panel_options(pet):
    w = pet
    w.panel.group.button(1).click()
    assert len(w.panel.tiles)==len(w.skins)
    w.panel.group.button(2).click()
    w.panel.slider.setValue(150)
    assert w.width()==360
    w.panel.switches["decor"].click()
    assert w.face.accessory
    w.panel.switches["quiet"].click()
    w.frame()
    assert w.face.lift == 0 and w.face.tilt == 0
    w.panel.switches["fixed"].click()
    assert w.fixed and not w.panel.switches["through"].isEnabled()


def test_receiving_error_is_visible(pet,monkeypatch):
    def fail(enabled):
        if enabled:
            raise OSError("unavailable")
    monkeypatch.setattr(pet.receiver,"enable",fail)
    pet.option("keyboard",True)
    assert "失败" in pet.signal_state("keyboard")
    assert not pet.key_enabled and not pet.receiver.active


def test_local_instance(app,tmp_path):
    main = Instance(app,tmp_path)
    assert main.acquire()
    notified = []
    main.requested.connect(lambda:notified.append(1))
    second = Instance(app,tmp_path)
    try:
        assert not second.acquire()
        QTest.qWait(450)
        assert notified==[1]
    finally:
        main.release()
    assert second.acquire()
    second.release()


def test_voice_clips():
    folder = project_root()/"voice"
    lines = json.loads((folder/"lines.json").read_text("utf8"))
    assert len(lines)==12
    for index in range(len(lines)):
        with wave.open(str(folder/f"{index}.wav")) as clip:
            assert .25 < clip.getnframes()/clip.getframerate() < 4
            assert any(clip.readframes(clip.getnframes()))


def test_typing_combo():
    m = Motion()
    for t in range(0,4200,100):
        m.beat(t)
    assert m.expression(4110,10,True).mood == "cool"
    m.beat(7100)
    assert m.streak == 1 and m.expression(7101,10,True).mood == "focus"


def test_zoned_input_and_rhythm_only(pet, monkeypatch):
    from ds_km_pet.input_win import Packet
    w = pet
    w.panel.close()
    w.option("keyboard", True)
    assert w.receiver.zoned and w.receiver.active
    assert Settings(w.settings.path.parent).get("zones",False,240)
    now = clock()
    monkeypatch.setattr("ds_km_pet.qt_window.clock", lambda: now)
    def tap(sc):
        nonlocal now
        p = Packet()
        p.header.kind, p.scan = 1, sc
        now += 200
        w.receiver.accept(p)
        p.flags = 1
        w.receiver.accept(p)
        now += 45
        w.frame()
        return w.pose, w.face.zones
    assert tap(30) == tap(30) == ((1,0),(0,4))
    assert tap(38) == ((0,1),(1,4))
    assert tap(57) == ((0,1),(1,6))
    w.option("zones",False)
    assert not w.receiver.zoned
    assert tap(30) == ((1,0),(1,4))
    assert tap(30) == ((0,1),(1,4))
    w.option("zones",True)
    w.change(next(s for s in w.skins if s.id=="kimi_live"))
    assert not w.receiver.zoned


def test_button_packet_edges(pet):
    from ds_km_pet.input_win import MousePacket
    r = pet.receiver
    out = []
    r.button.connect(out.append)
    packet = MousePacket()
    packet.buttons = 1
    r.accept_mouse(packet)
    r.mouse_active = True
    for flag in (0, 1, 2, 4, 8, 0x400, 0x400):
        packet.buttons = flag
        packet.wheel = -120 if len(out) == 3 else 120
        r.accept_mouse(packet)
    r.mouse_active = False
    assert out == [1,2,3,4]


def test_fullscreen_preserves_user_state(pet):
    w = pet
    w.panel.close()
    w.option("keyboard", True)
    w.foreground = Namespace(covers=lambda hwnd: True)
    w.option("avoid", True)
    assert w.auto_hidden and not w.receiver.active and not w.isVisible()
    assert not w.timer.isActive() and not w.hidden_by_user
    w.foreground.covers = lambda hwnd: False
    w.check_fullscreen()
    assert w.isVisible() and w.receiver.active
    w.toggle_pause()
    w.foreground.covers = lambda hwnd: True
    w.check_fullscreen()
    w.option("avoid", False)
    assert w.paused and not w.receiver.active and w.isVisible()
    w.hidden_by_user = True
    w.hide()
    w.option("avoid", True)
    w.check_fullscreen()
    assert not w.isVisible()


def test_tap_asset():
    with wave.open(str(project_root()/"voice/tap.wav"),"rb") as wav:
        assert wav.getnframes()/wav.getframerate() < .08
        assert any(wav.readframes(wav.getnframes()))

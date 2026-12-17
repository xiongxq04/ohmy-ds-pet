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


def test_hairpins_follow_skin_and_persist(pet):
    pet.panel.group.button(4).click()
    tiles = pet.panel.pin_tiles
    pet.change(next(s for s in pet.skins if s.id == "gpt_live"))
    assert pet.pins == ("gpt", "")
    tiles[0, "claude"].click()
    tiles[1, "kimi"].click()
    assert pet.pins == ("claude", "kimi")
    from PySide6.QtWidgets import QPushButton
    actions = {b.text(): b for b in pet.panel.stack.currentWidget().findChildren(QPushButton)}
    actions["交换左右"].click()
    assert pet.pins == ("kimi", "claude")
    pet.change(next(s for s in pet.skins if s.id == "fox"))
    assert pet.pins == ("", "")
    tiles[0, "gpt"].click()
    assert pet.pins == ("gpt", "")
    pet.change(next(s for s in pet.skins if s.id == "gpt_live"))
    assert pet.pins == ("kimi", "claude")
    actions["全部摘下"].click()
    saved = Settings(pet.settings.path.parent).get("hairpins", {}, 240)
    assert saved == {"fox": ("gpt", ""), "gpt_live": ("", "")}
    actions["恢复默认"].click()
    assert pet.pins == ("gpt", "")


def test_invalid_hairpin_ignored_without_reset(tmp_path):
    data = {"schema": 1, "skin_id": "fox", "hairpins": {
        "fox": ["kimi", ""], "bad": ["../../x", ""], "broken": [[], 42]}}
    (tmp_path / "settings.json").write_text(json.dumps(data))
    stored = Settings(tmp_path)
    assert stored.get("skin", None, 240) == "fox"
    assert stored.get("hairpins", {}, 240) == {"fox": ("kimi", "")}


def test_all_hairpin_combinations(pet):
    from itertools import product
    from ds_km_pet.hairpins import BRANDS, FITTINGS
    pet.option("paused", True)
    for skin in pet.skins:
        if skin.id not in FITTINGS:
            continue
        pet.change(skin)
        pet.face = Expression(tilt=4, lift=6, accessory=True)
        frames = set()
        for pins in product(("", *BRANDS), repeat=2):
            pet.wear(pins)
            frame = pet.grab().toImage()
            frames.add(hash(bytes(frame.constBits())))
        assert len(frames) == 16, skin.id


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
    assert tap(30) == tap(30) == ((0,1),(1,5))
    assert tap(38) == ((1,0),(1,4))
    assert tap(57) == ((0,1),(1,6))
    w.option("zones",False)
    assert not w.receiver.zoned
    assert tap(30) == ((1,0),(1,4))
    assert tap(30) == ((0,1),(1,4))
    w.option("zones",True)
    w.change(next(s for s in w.skins if s.id=="kimi_live"))
    assert not w.receiver.zoned


def test_keyboard_faces_the_pet(pet):
    from ds_km_pet.input_win import keyboard_zone
    from ds_km_pet.keycaps import LABELS
    caps = pet.rig.caps
    # Screen Y grows toward the viewer. Near the pet, the keyboard is narrower.
    assert caps[57].y < caps[44].y < caps[30].y < caps[16].y < caps[2].y
    assert caps[44].width < caps[2].width
    assert caps[28].x < caps[38].x < caps[31].x < caps[30].x
    assert caps[14].x < caps[11].x < caps[2].x
    for first, labels in ((2,"1234567890"),(16,"QWERTYUIOP"),(30,"ASDFGHJKL"),(44,"ZXCVBNM")):
        codes = range(first,first+len(labels))
        assert "".join(LABELS[k] for k in codes) == labels
        assert all(caps[k].x > caps[k+1].x for k in codes[:-1])
    for scan,side in ((30,1),(31,1),(38,0),(28,0),(14,0),(2,1),(11,0),(57,1)):
        m = Motion()
        m.beat(0,keyboard_zone(scan,0),scan)
        assert m.pose(45)[side]==1 and m.targets[side]==scan

    # Check the rendered key bed itself. A rotated cap table alone would
    # leave the original spacebar on the viewer's side.
    board = pet.rig.board
    space = caps[57]
    for x in (-95,0,95):
        column = round(space.x+x)-307
        assert board.pixelColor(column,round(space.y)-1108).name()=="#78d9fc"
        assert board.pixelColor(column,round(caps[2].y)-1108).name()!="#78d9fc"


def test_precise_packets_and_lifetime(pet,monkeypatch):
    from ds_km_pet.input_win import Packet
    from ds_km_pet.keycaps import LABELS
    w = pet
    w.panel.close()
    w.typing_mode(2)
    assert not w.receiver.active and not w.key_labels
    assert len(set(w.rig.caps.values())) == len(LABELS) == 39
    assert w.rig.caps[30].x > w.rig.caps[31].x
    w.option("keyboard",True)
    w.option("key_labels",True)
    now = clock()
    monkeypatch.setattr("ds_km_pet.qt_window.clock", lambda: now)
    monkeypatch.setattr(w.receiver,"supported_layout",lambda:True)
    def tap(scan,flags=0):
        p = Packet()
        p.header.kind,p.scan,p.flags = 1,scan,flags
        w.receiver.accept(p)
        w.receiver.accept(p)
        p.flags |= 1
        w.receiver.accept(p)
    tap(30)
    assert w.face.targets == (None,30) and w.motion.streak == 1
    now += 20
    tap(31)
    assert w.face.flash == 31 and w.face.targets == (None,30)
    assert list(w.feedback.labels)==[30,31]
    for key in (30,38,57,28,14):
        now += 85
        tap(key)
        assert len(w.feedback.labels) <= 3
    assert list(w.feedback.labels)==[57,28,14]
    now += 500
    w.frame()
    assert not w.feedback.labels and not w.feedback.flash
    assert w.face.targets == (None,None) and not w.motion.pending_target
    tap(28,2)
    tap(1)
    monkeypatch.setattr(w.receiver,"supported_layout",lambda:False)
    tap(30)
    assert not w.feedback.labels and not w.feedback.flash
    data = json.loads(w.settings.path.read_text())
    assert data["keyboard_regions"] and data["whale_precise"]
    assert not any(k in data for k in ("key_labels","targets","labels","flash"))


@pytest.mark.parametrize("config,expected", [
    ({"keyboard_enabled":False,"keyboard_regions":False},(False,False,False)),
    ({"keyboard_enabled":True},(True,False,False)),
    ({"keyboard_enabled":True,"keyboard_regions":True},(True,True,False)),
    ({"keyboard_enabled":True,"keyboard_regions":False,"whale_precise":True},(True,False,False)),
    ({"keyboard_enabled":True,"keyboard_regions":True,"whale_precise":True},(True,True,True)),
])
def test_upgrade_keeps_authorization_and_mode(app,tmp_path,monkeypatch,config,expected):
    from ds_km_pet.input_win import Receiver
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    monkeypatch.setattr(QSystemTrayIcon,"isSystemTrayAvailable",lambda:False)
    monkeypatch.setattr(Receiver,"_register",lambda *args:None)
    folder = tmp_path/"ds-KM-pet"
    folder.mkdir()
    (folder/"settings.json").write_text(json.dumps(dict(schema=1,**config)))
    w = PetWindow(ROOT,catalog(ROOT)[0],Namespace(demo=False,smoke_test=False,skin=None))
    try:
        w.show()
        w.reset_motion()
        assert (w.receiver.active,w.receiver.zoned,w.receiver.precise)==expected
        assert not w.key_labels and not w.feedback.labels
        assert w.rebound
    finally:
        w.close()
        app.processEvents()


def test_precise_all_keys_fast_then_rhythm(pet,monkeypatch):
    from ds_km_pet.input_win import Packet
    from ds_km_pet.keycaps import LABELS
    w = pet
    w.panel.close()
    w.typing_mode(2)
    w.option("keyboard",True)
    w.option("key_labels",True)
    now = clock()
    monkeypatch.setattr("ds_km_pet.qt_window.clock",lambda:now)
    monkeypatch.setattr(w.receiver,"supported_layout",lambda:True)
    packet = Packet()
    packet.header.kind = 1
    for interval in (200,125,50,20):
        for scan in LABELS:
            now += interval
            packet.scan,packet.flags = scan,0
            w.receiver.accept(packet)
            packet.flags = 1
            w.receiver.accept(packet)
            assert w.face.flash==scan and list(w.feedback.labels)[-1]==scan
            assert len(w.feedback.labels)<=3
            if interval>=125:
                assert scan in w.face.targets
        now += 600
        w.frame()
        assert not w.feedback.labels and not w.feedback.flash and w.face.targets==(None,None)
        assert w.motion.pending is None
    w.typing_mode(0)
    for scan in (30,31):
        packet.scan,packet.flags = scan,0
        now += 150
        w.receiver.accept(packet)
        assert w.face.targets==(None,None) and not w.feedback.labels and not w.face.flash


def test_preview_isolates_prior_pending_key_and_real_input(pet,monkeypatch):
    w = pet
    w.typing_mode(2)
    w.option("keyboard",True)
    w.option("key_labels",True)
    now = clock()
    monkeypatch.setattr("ds_km_pet.qt_window.clock",lambda:now)
    monkeypatch.setattr("ds_km_pet.companion.clock",lambda:now)
    w.receiver.target.emit(5,14)
    now += 35
    w.receiver.target.emit(4,38)
    assert w.motion.pending_target==38
    w.panel.demo()
    assert w.motion.pending_target is None and not w.feedback.labels
    w.receiver.target.emit(5,14)
    QTest.qWait(35)
    assert list(w.feedback.labels)==[30] and w.last_key<0
    assert w.face.targets==(None,30)


@pytest.mark.parametrize("event",["lock","suspend","pause","hidden","disconnect","skin","off","rhythm"])
def test_precise_clear(pet,event):
    w = pet
    w.panel.close()
    w.typing_mode(2)
    w.option("keyboard",True)
    w.option("key_labels",True)
    w.beat(0,30)
    assert w.feedback.labels and w.face.flash
    if event in ("lock","suspend"):
        attr = "locked" if event=="lock" else "suspended"
        for state in (True,False):
            setattr(w.receiver,attr,state)
            w.receiver.state_changed.emit()
    elif event=="pause":
        w.toggle_pause()
        w.toggle_pause()
    elif event=="hidden":
        w.auto_hidden = True
        w.reset_motion()
    elif event=="disconnect":
        w.receiver.disconnected.emit()
    elif event=="skin":
        for name in ("kimi_live","whale_live"):
            w.change(next(s for s in w.skins if s.id==name))
            assert w.receiver.precise == (name=="whale_live")
    elif event=="off":
        w.option("keyboard",False)
    else:
        w.typing_mode(0)
        assert not w.receiver.zoned and not w.receiver.precise
    assert not w.key_labels and not w.feedback.labels and not w.feedback.flash
    assert w.motion.pending_target is None and w.face.targets == (None,None)


@pytest.mark.parametrize("name", ["whale_live","claude_live","gpt_live","kimi_music_live"])
def test_desk_preview_without_live_labels(pet,name):
    w = pet
    w.change(next(s for s in w.skins if s.id == name))
    w.typing_mode(0)
    w.panel.refresh()
    assert w.can_target() and w.panel.labels_row.isVisible()
    assert not w.panel.switches["key_labels"].isEnabled()
    w.panel.demo()
    QTest.qWait(60)
    assert w.sample_keys() and 30 in w.feedback.labels
    assert w.face.precise and w.face.targets == (None,30)
    assert not (w.targeting() or w.key_labels or w.receiver.precise or w.receiver.active)
    assert not w.grab().isNull()
    w.panel.hide()
    assert not w.sample_keys()
    w.reset_motion()
    w.beat(0,30)
    assert not w.feedback.labels and w.face.flash is None
    w.typing_mode(2)
    w.option("key_labels",True)
    w.beat(4,38)
    assert w.face.targets==(38,None) and list(w.feedback.labels)==[38]
    caps = w.rig.caps
    assert caps[30].x>caps[38].x and caps[57].y<caps[2].y
    assert w.rig.board.pixelColor(round(caps[57].x)-307,round(caps[57].y)-1108).name()==w.rig.palette.space


def test_precise_preview_and_prompts(pet,monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    w = pet
    monkeypatch.setattr(QMessageBox,"question",lambda *args:QMessageBox.No)
    w.panel.modes.button(2).click()
    assert not w.precise
    monkeypatch.setattr(QMessageBox,"question",lambda *args:QMessageBox.Yes)
    w.panel.modes.button(2).click()
    w.panel.switches["key_labels"].click()
    assert w.targeting() and w.key_labels
    w.panel.demo()
    QTest.qWait(50)
    assert w.feedback.labels and w.last_key<0 and not w.receiver.active
    w.panel.switches["key_labels"].click()
    assert not w.feedback.labels and w.targeting()
    w.option("rebound",False)
    assert Settings(w.settings.path.parent).get("rebound",True,240) is False


@pytest.mark.parametrize("file",["head.json","keyboard.json","lids.json"])
def test_whale_partial_rig_fallback(pet,tmp_path,file):
    import shutil
    from ds_km_pet.skins import read_skin
    folder = tmp_path/"whale_live"
    shutil.copytree(ROOT/"whale_live",folder)
    (folder/file).write_text('{"schema":1,"canvas":[1,2]}')
    prepared = read_skin(folder)
    assert prepared[0].interactive
    assert prepared[2].articulated == (file!="head.json")
    assert bool(prepared[2].caps) == (file!="keyboard.json")
    assert bool(prepared[2].eyelids) == (file!="lids.json")
    old = pet.rig
    pet.commit(prepared)
    assert pet.rig is old


def test_whale_parts_and_missing_atlas(pet,tmp_path):
    import shutil
    from ds_km_pet.skins import read_skin
    from ds_km_pet.whale_parts import GROUPS
    rig = pet.rig
    assert set(rig.parts.sprites) == {k for group in GROUPS.values() for k in group}
    assert not hasattr(rig, "base")
    assert sum(img.sizeInBytes() for img in rig.parts.sprites.values()) < 2*1024**2
    for sprite in rig.parts.sprites.values():
        assert sprite.hasAlphaChannel()
        assert sprite.pixelColor(0,0).alpha() < 10
        # The two curled locks have a transparent opening through the middle.
        assert any(sprite.pixelColor(x,sprite.height()//2).alpha() > 180
                   for x in range(0,sprite.width(),8))
    folder = tmp_path/"whale_live"
    shutil.copytree(ROOT/"whale_live",folder,ignore=shutil.ignore_patterns("arms.png"))
    skin, _, fallback = read_skin(folder)
    assert skin.interactive and fallback.parts is None
    assert fallback.articulated and fallback.caps and hasattr(fallback, "base")


def test_labels_preserve_transparent_pixels(pet):
    from PySide6.QtGui import QImage,QPainter
    w = pet
    w.panel.close()
    w.typing_mode(2)
    w.option("key_labels",True)
    for width in (168,240,384):
        w.resize_pet(width)
        image = QImage(width,width,QImage.Format_ARGB32_Premultiplied)
        image.fill(0)
        p = QPainter(image)
        p.scale(width/240,width/240)
        w.draw_pet(p)
        p.end()
        before = image.copy()
        for target in (30,31,57):
            w.feedback.strike(w.last_frame,target,True)
        p = QPainter(image)
        p.scale(width/240,width/240)
        w.feedback.draw(p,w.rig.caps,w.last_frame,False,width)
        p.end()
        assert image != before
        assert image.convertToFormat(QImage.Format_Alpha8)==before.convertToFormat(QImage.Format_Alpha8)
        w.feedback.labels.clear()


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

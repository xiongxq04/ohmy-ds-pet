"""Transparent desktop pet. The demo uses only generated timing and geometry."""
from math import cos, sin
from dataclasses import replace
from random import randint
import sys

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QStyle, QSystemTrayIcon, QWidget

from .app import embedded_root
from .controller import Expression, Motion
from .keycaps import Feedback
from .hairpins import EMPTY, draw_pins, recommended, valid_pair
from .settings import Settings
from .companion import Companion, clock
from .instance import Instance
from .skins import Watcher, read_skin


def draw_demo(p, pose, gaze):
    # Geometric test rig with independent pupils, keyboard and two paws.
    p.setPen(QPen(QColor("#202c58"), 3))
    p.setBrush(QColor("#91c8ff"))
    for x in (63, 177):
        p.drawEllipse(QPointF(x, 65), 27, 29)
    p.drawRoundedRect(QRectF(33, 49, 174, 148), 60, 60)
    for x in (85, 155):
        p.setBrush(QColor("white"))
        p.drawEllipse(QPointF(x, 110), 25, 29)
        p.setBrush(QColor("#223056"))
        px, py = x + gaze[0]*10, 110 + gaze[1]*12
        p.drawEllipse(QPointF(px, py), 12, 14)
        p.setBrush(QColor("white"))
        p.drawEllipse(QPointF(px-3, py-4), 4, 4)
    p.drawArc(109, 133, 22, 13, 180*16, 180*16)
    p.setBrush(QColor("#d8eaff"))
    p.drawRoundedRect(QRectF(18, 177, 204, 45), 10, 10)
    for i in range(9):
        p.setBrush(QColor("#fffffa"))
        p.drawRoundedRect(QRectF(27 + 21*i, 189, 17, 20), 4, 4)
    for x, depth in zip((77, 163), pose):
        p.setBrush(QColor("#fff7ed"))
        p.drawEllipse(QPointF(x, 163+23*depth), 26, 19)


class PetWindow(Companion, QWidget):
    def __init__(self, root, skins, args):
        super().__init__()
        self.root, self.skins, self.args = root, skins, args
        self.test = args.demo or args.smoke_test
        self.settings = None if self.test else Settings()
        self.watcher = self.rig = self.deferred = None
        self.errors = {}
        self.missing = 0
        self.hidden_by_user = False
        self.face = Expression()
        self.status = ""
        self.setWindowTitle("ds-KM-pet")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, self.pref("top", True))
        self.skin = None
        self.outfits = self.pref("hairpins", {})
        self.pins = EMPTY
        self.tray = None
        self.receiver = None
        self.paused = self.menu_open = self.dragged = False
        self.press = None
        self.motion = Motion(clock())
        self.feedback = Feedback()
        self.had_feedback = False
        self.epoch = self.last_frame = clock()
        self.pose = (0, 0)
        self.gaze = (0, 0)
        self.demo_index = -1
        self.key_enabled = self.pref("keyboard", False)
        self.pointer = self.pref("pointer", False)
        self.paints = 0
        self.init_companion()
        self.egg_at = clock() + randint(90000,180000)
        self.resize_pet(self.pref("width", 240))
        self.home()
        pos = self.pref("pos", QPoint(-99999, -99999))
        if QApplication.screenAt(pos + self.rect().center()):
            self.move(pos)
            self.constrain()
        if args.demo:
            sample = next((s for s in skins if s.interactive), None)
            if sample:
                self.change(sample, False)
        elif skins:
            selected = args.skin or self.pref("skin", "whale_live")
            self.change(next((s for s in skins if s.id == selected), skins[0]), False)
        if not self.test and QSystemTrayIcon.isSystemTrayAvailable():
            if self.windowIcon().isNull():
                self.setWindowIcon(self.style().standardIcon(QStyle.SP_ComputerIcon))
            self.tray = QSystemTrayIcon(self.windowIcon(), self)
            self.tray.setToolTip("ds-KM-pet · 双击找回，右键设置")
            self.tray.activated.connect(self.tray_action)
            self.tray.show()
            self.setWindowFlag(Qt.WindowTransparentForInput, self.pref("through", False))
        if not self.test and sys.platform == "win32":
            from .input_win import Receiver
            self.receiver = Receiver()
            self.receiver.pulse.connect(self.beat)
            self.receiver.target.connect(self.beat)
            self.receiver.disconnected.connect(lambda: self.reset_motion(revoke=True))
            self.receiver.button.connect(self.button_action)
            self.receiver.state_changed.connect(self.reset_motion)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.frame)
        if not self.test:
            self.watcher = Watcher(root, self)
            self.watcher.ready.connect(self.loaded)
            self.poll = QTimer(self)
            self.poll.timeout.connect(self.refresh)
            # The single-file executable unpacks a fixed set of bundled skins.
            if root.parent != embedded_root():
                self.poll.start(1000)
            QApplication.instance().screenRemoved.connect(self.screen_removed)
        self.setAccessibleName("单击互动，长按摸头，右键设置")

    def pref(self, name, default):
        if self.settings is None:
            return default
        return self.settings.get(name, default, self.width())

    def save(self, name, value):
        if self.settings is not None:
            if name == "keyboard":
                self.settings.set("zones", self.zones)
            self.settings.set(name, value, self)
            self.settings.sync()
            if self.settings.error:
                self.status = "设置未保存，当前会话仍可用"

    def screen_removed(self, screen):
        self.constrain()
        self.save("pos", self.pos())

    def home(self):
        area = QApplication.primaryScreen().availableGeometry()
        self.move(area.right()-self.width()-23, area.bottom()-self.height()-23)

    def constrain(self):
        screen = QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()
        area = screen.availableGeometry()
        self.move(max(area.left(), min(self.x(), area.right()+1-self.width())),
                  max(area.top(), min(self.y(), area.bottom()+1-self.height())))

    def resize_pet(self, size):
        old = self.width()
        size = max(168, min(384, size))
        self.setFixedSize(size, size)
        self.move(self.pos() + QPoint((old-size)//2, old-size))
        self.constrain()

    def change(self, skin, persist=True):
        self.commit(read_skin(self.root / skin.id), persist)

    def commit(self, prepared, persist=False):
        skin, image, rig = prepared
        if (self.has_desk() and skin.id == self.skin.id and rig
                and ((getattr(self.rig,"articulated",False) and not getattr(rig,"articulated",False))
                     or (getattr(self.rig,"eyelids",None) and not getattr(rig,"eyelids",None))
                     or (self.can_target() and not getattr(rig,"caps",None)))):
            self.status = "素材更新不完整，保留上次画面"
            return
        if skin.thumbnail is not None:
            image = skin.thumbnail
        source = QPixmap.fromImage(image)
        if source.isNull() or not source.hasAlphaChannel():
            raise RuntimeError(f"无法加载透明 PNG {skin.image}")
        self.skin, self.source, self.rig = skin, source, rig
        self.pins = self.outfits.get(skin.id, recommended(skin.id))
        if self.has_desk() and not getattr(rig,"articulated",False):
            self.status = "缺少头部图层，使用固定头姿"
        elif self.has_desk() and not self.can_target():
            self.status = "缺少键位，精准模式不可用"
        else:
            self.status = ""
        self.setWindowIcon(QIcon(source))
        if self.tray:
            self.tray.setIcon(self.windowIcon())
        if persist and not skin.warning:
            self.save("skin", skin.id)
        self.missing = 0
        if self.watcher and not self.hidden_by_user and not self.auto_hidden:
            self.show()
        if hasattr(self, "timer"):
            self.reset_motion(revoke=True)

    def refresh(self, force=False):
        if self.watcher and not (self.menu_open or self.dragged or self.deferred):
            self.watcher.request(self.skins, self.skin.id if self.skin else None, force)

    def choose(self, skin, persist=True):
        if self.watcher:
            self.persist_choice = persist
            self.watcher.request(self.skins, skin.id, select=True)
        else:
            self.change(skin, persist)

    def loaded(self, ticket, result):
        if ticket != self.watcher.ticket:
            return
        if self.dragged or self.menu_open:
            self.deferred = (ticket, result)
            return
        self.watcher.busy = False
        if isinstance(result, str):
            self.status = "保留原画面 · " + result
            self.missing = 0
            return
        skins, errors, prepared = result
        if skins is None:
            if self.skin and self.skin.id == prepared[0].id and self.rig and not prepared[2]:
                if prepared[0].warning or not (self.root / self.skin.id / "rig.json").is_file():
                    self.status = "分层素材不完整，保留上次画面"
                    return
            self.commit(prepared, self.persist_choice)
            return
        self.skins, self.errors = skins, errors
        self.status = "素材更新中 · " + "、".join(errors) if errors else ""
        if self.settings and self.settings.error:
            self.status = "设置未保存，当前会话仍可用"
        if self.skin:
            current = self.skin.id
            if current in errors:
                self.missing = 0
                return
            new = next((s for s in skins if s.id == current), None)
            if new:
                self.missing = 0
                if self.rig and not new.interactive and not (self.root/current/"rig.json").is_file():
                    self.status = "分层清单缺失，保留上次画面"
                elif prepared:
                    self.commit(prepared)
                return
            self.missing += 1
            if self.missing < 2:
                return
        if skins:
            selected = self.args.skin or self.pref("skin", "whale_live")
            self.choose(next((s for s in skins if s.id == selected), skins[0]), False)
        else:
            self.skin = self.rig = None
            if self.tray:
                self.hide()
            self.reset_motion()

    def flush_load(self):
        if self.deferred:
            args, self.deferred = self.deferred, None
            self.loaded(*args)

    def has_desk(self):
        return bool(getattr(self.rig, "desk_motion", False))

    def can_target(self):
        return self.has_desk() and bool(getattr(self.rig,"caps",None))

    def sample_keys(self):
        return bool(self.panel and self.panel.preview and self.can_target())

    def targeting(self):
        return self.precise and self.zones and self.can_target()

    def running(self):
        blocked = self.receiver and (self.receiver.locked or self.receiver.suspended)
        return bool(self.args.demo or self.skin) and self.isVisible() and not (self.paused or self.menu_open or self.dragged or blocked or self.auto_hidden)

    def reset_motion(self, revoke=False):
        self.feedback = Feedback(self.rig.palette) if self.has_desk() else Feedback()
        if self.panel:
            self.panel.preview = False
        if revoke or self.paused or self.hidden_by_user or self.auto_hidden or not self.targeting() or (
                self.receiver and (self.receiver.locked or self.receiver.suspended)):
            self.key_labels = False
        self.motion = Motion(clock())
        self.last_frame = clock()
        self.face = Expression(accessory=self.decor, precise=self.targeting(),
                               mood="shy" if self.dragged and not self.paused else "idle")
        self.pose = self.gaze = (0, 0)
        self.last_key = self.last_mouse = -10000
        self.mouse_subscription(False)
        if self.bar:
            self.bubble.hide()
            self.silence()
        self.update()
        if self.receiver:
            self.receiver.zoned = self.zones and self.has_desk()
            self.receiver.precise = self.targeting()
            try:
                self.receiver.enable(bool(self.running() and self.rig and self.key_enabled))
            except OSError as exc:
                self.key_enabled = False
                self.key_labels = False
                self.save("keyboard", False)
                self.input_error = "启动失败，请重试或检查系统权限"
                if not (self.panel and self.panel.isVisible()):
                    QMessageBox.warning(self, "键盘响应失败", str(exc))
        if self.running() and (self.args.demo or self.rig):
            self.timer.start(16 if self.args.demo else 50)
        else:
            self.timer.stop()

    def stroke(self, now, zone, target=None):
        region = zone if zone is not None and 0 <= zone <= 6 and self.zones and self.has_desk() else None
        if self.targeting() and target in self.rig.caps and region is not None:
            self.feedback.strike(now,target,self.key_labels)
        else:
            target = None
        self.motion.beat(now,region,target)

    def beat(self, zone=-1, target=None):
        if self.panel and self.panel.preview:
            return
        if self.running() and (self.rig or self.args.demo):
            self.last_key = clock()
            self.stroke(self.last_key, zone, target)
            self.tap_sound(self.last_key)
            if self.motion.streak == 42:
                self.say(4)
            self.frame()

    def cursor_delta(self):
        point = QCursor.pos()
        w, h = self.rig.size
        scale = (219 if self.has_desk() else 226) / max(w, h)
        x, y = self.rig.center
        center = QPoint(round((120 + (x-w/2)*scale)*self.width()/240),
                        round((234 + (y-h)*scale)*self.width()/240))
        return point, point - self.mapToGlobal(center), self.width()*226/240

    def button_action(self, button):
        if self.panel and self.panel.preview:
            return
        if self.running() and self.rig and self.buttons_link:
            _, delta, width = self.cursor_delta()
            if (button <= 2 or self.has_desk()) and QPoint.dotProduct(delta, delta) <= (.75 * width)**2:
                self.motion.mouse(clock(), button)
                self.frame()

    def frame(self):
        if not self.running():
            self.timer.stop()
            return
        now = clock()
        t = now - self.epoch
        dt = now - self.last_frame
        self.last_frame = now
        gaze = (0, 0)
        if self.args.demo:
            if t // 300 != self.demo_index:
                self.demo_index = t // 300
                self.motion.beat(now, (0, 2, 4, 5, 6)[self.demo_index%5] if self.has_desk() else None)
            gaze = self.motion.look(360*cos(t/750), 240*sin(t/750), 240, dt)
        elif self.rig and (self.pointer or self.buttons_link) and not (self.panel and self.panel.preview):
            point, delta, width = self.cursor_delta()
            if self.pointer:
                previous = self.motion.cursor
                gaze = self.motion.pointer(now, point.toTuple(), delta.x(), delta.y(), width, dt)
                if self.motion.cursor is not None and previous != self.motion.cursor:
                    self.last_mouse = now
            if self.buttons_link:
                self.mouse_subscription(QPoint.dotProduct(delta, delta) <= (.75 * width)**2)
        if not self.test and not self.quiet and self.rig and now >= self.egg_at:
            if now-self.motion.activity > 25000:
                self.motion.react(now,"stars",2000)
                self.say(5)
            self.egg_at = now + randint(90000,180000)
        pose = self.motion.pose(now)
        gaze = tuple(round(x, 3) for x in gaze)
        face = self.motion.expression(now, dt, self.key_enabled or self.pointer or self.buttons_link,
                                      self.has_desk(), self.quiet, self.rebound)
        if face.lean > 0 and self.motion.cursor is None and not self.args.demo:
            gaze = (0, round(face.lean * .64, 2))
        feedback = self.feedback.advance(now,self.quiet)
        if self.decor or self.targeting() or self.sample_keys():
            face = replace(face,accessory=self.decor, precise=self.targeting() or self.sample_keys(),
                           flash=self.feedback.flash[0] if self.feedback.flash else None)
        if feedback or self.had_feedback or (pose, gaze, face) != (self.pose, self.gaze, self.face):
            self.pose, self.gaze, self.face = pose, gaze, face
            self.update()
        self.had_feedback = feedback
        active = (feedback or self.args.demo or any(pose) or face.lids != "open" or face.mouse or
                  face.wheel or .01 <= face.grip < 1 or
                  self.motion.pending is not None or
                  (self.motion.cursor is not None and now-self.motion.moved < 250))
        if self.rig or self.args.demo or face.smile or now < self.motion.until:
            if self.motion.asleep:
                interval = 100
            else:
                interval = 16 if active else 32 if self.motion.cursor is not None or face.lean else 50
            if not self.timer.isActive() or self.timer.interval() != interval:
                self.timer.start(interval)
        else:
            self.timer.stop()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.scale(self.width()/240, self.height()/240)
        self.draw_pet(p)
        p.end()
        self.paints += 1
        if self.panel and self.panel.isVisible():
            self.panel.stage.update()

    def wear(self, pins):
        if not self.skin or not valid_pair(pins):
            return
        self.pins = self.outfits[self.skin.id] = tuple(pins)
        self.save("hairpins", self.outfits)
        self.update()
        if self.panel:
            self.panel.stage.update()
            self.panel.refresh()

    def draw_pet(self, p):
        if self.rig:
            self.rig.paint(p, self.pose, self.gaze, self.face, self.skin.id, self.pins)
            if self.sample_keys() or (self.key_labels and self.targeting()):
                self.feedback.draw(p,self.rig.caps,self.last_frame,self.quiet,self.width())
        elif self.args.demo:
            draw_demo(p, self.pose, self.gaze)
        elif self.skin:
            ratio = 228 / max(self.source.width(), self.source.height())
            w, h = self.source.width()*ratio, self.source.height()*ratio
            p.drawPixmap(QRectF(120-w/2, 234-h, w, h), self.source, QRectF(self.source.rect()))
            draw_pins(p, self.skin.id, self.pins)
            if self.face.smile:
                p.setPen(QPen(QColor(self.skin.accent), 2))
                p.setBrush(QColor("#ffdf83"))
                p.drawEllipse(QPointF(206, 32), 7, 7)
                p.drawEllipse(QPointF(220, 20), 3, 3)
        else:
            p.setPen(QColor("white"))
            p.setBrush(QColor("#28355a"))
            p.drawRoundedRect(QRectF(15, 90, 210, 60), 12, 12)
            p.drawText(QRectF(15, 90, 210, 60), Qt.AlignCenter, "等待皮肤 · 右键退出")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.press = event.globalPosition().toPoint()
            self.origin = self.pos()
            self.petted = False
            self.pressed_at = clock() if event.position().y() < self.height()*.60 else None
        elif event.button() == Qt.RightButton:
            self.menu(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event):
        if self.press is None or self.fixed:
            return
        delta = event.globalPosition().toPoint() - self.press
        if not self.dragged and delta.manhattanLength() >= QApplication.startDragDistance():
            self.dragged = True
            self.reset_motion()
        if self.dragged:
            self.move(self.origin + delta)

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton or self.press is None:
            return
        self.press = None
        if self.dragged:
            self.dragged = False
            self.constrain()
            self.save("pos", self.pos())
            self.reset_motion()
            self.flush_load()
            if self.running():
                self.react("shy")
                self.say(3)
        elif not self.petted:
            self.touch()

    def wheelEvent(self, event):
        if self.fixed or (self.buttons_link and self.has_desk() and
                          not event.modifiers() & Qt.ControlModifier):
            return
        self.resize_pet(self.width() + (12 if event.angleDelta().y() > 0 else -12))
        self.save("width", self.width())
        self.save("pos", self.pos())

    def tray_action(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.open_panel()
        elif reason == QSystemTrayIcon.Context:
            self.menu(QCursor.pos())
        elif reason == QSystemTrayIcon.DoubleClick:
            self.recover()

    def recover(self):
        self.setWindowFlag(Qt.WindowTransparentForInput, False)
        self.hidden_by_user = False
        self.auto_hidden = False
        self.save("through", False)
        self.home()
        self.show()
        self.save("pos", self.pos())
        self.reset_motion()

    def menu(self, point):
        if self.menu_open:
            return
        self.menu_open = True
        self.reset_motion()
        menu = QMenu()
        controls = menu.addAction("打开设置") if not self.test else None
        menu.addAction("合成演示" if self.args.demo else self.skin.title if self.skin else "等待皮肤").setEnabled(False)
        if self.status:
            menu.addAction(self.status[:70]).setEnabled(False)
        choices = {}
        if not self.args.demo:
            sub = menu.addMenu("切换角色")
            for skin in self.skins:
                item = sub.addAction(skin.title)
                item.setCheckable(True)
                item.setChecked(bool(self.skin and skin.id == self.skin.id))
                choices[item] = skin
            reload_action = menu.addAction("重新加载皮肤目录")
            menu.addSeparator()
            key = menu.addAction("后台敲击反馈")
            key.setEnabled(bool(self.receiver and self.rig))
            key.setCheckable(True)
            key.setChecked(bool(self.rig and self.key_enabled))
            rhythm = menu.addAction("仅跟节奏")
            rhythm.setEnabled(self.has_desk() and self.zones)
            pointer = menu.addAction("靠近时跟随光标")
            pointer.setCheckable(True)
            pointer.setEnabled(bool(self.rig))
            pointer.setChecked(bool(self.rig and self.pointer))
        else:
            key = pointer = reload_action = rhythm = None
        sound = menu.addAction("中文语音") if not self.test else None
        if sound:
            sound.setCheckable(True)
            sound.setChecked(self.speech)
        pause = menu.addAction("恢复互动" if self.paused else "暂停互动")
        top = menu.addAction("始终置顶")
        top.setCheckable(True)
        top.setChecked(bool(self.windowFlags() & Qt.WindowStaysOnTopHint))
        through = menu.addAction("鼠标穿透")
        through.setCheckable(True)
        through.setChecked(bool(self.windowFlags() & Qt.WindowTransparentForInput))
        through.setEnabled(bool(self.tray))
        hide = menu.addAction("显示" if self.hidden_by_user else "隐藏")
        hide.setEnabled(bool(self.tray))
        home = menu.addAction("回到主屏")
        menu.addSeparator()
        quit_action = menu.addAction("退出")
        result = menu.exec(point)
        self.menu_open = False
        try:
            if result is None:
                pass
            elif result == controls:
                self.open_panel()
            elif result == quit_action:
                self.close()
                return
            elif result in choices:
                self.choose(choices[result])
            elif result == reload_action:
                self.refresh(True)
            elif result == rhythm:
                self.typing_mode(0)
            elif result == key:
                self.key_enabled = not self.key_enabled and QMessageBox.question(
                    self, "启用后台敲击反馈？",
                    "输入密码时也会触发动作。精准模式会显示按键位置。"
                    "不保存输入内容。可右键切换到仅跟节奏。"
                ) == QMessageBox.Yes
                if not self.key_enabled:
                    self.key_labels = False
                self.input_error = ""
                self.save("keyboard", self.key_enabled)
            elif result == pointer:
                self.pointer = not self.pointer
                self.save("pointer", self.pointer)
            elif result == sound:
                self.option("speech",sound.isChecked())
                self.flush_load()
                return
            elif result == pause:
                self.toggle_pause()
            elif result in (top, through):
                visible = self.isVisible()
                self.setWindowFlag(Qt.WindowStaysOnTopHint if result == top else Qt.WindowTransparentForInput,
                                   result.isChecked())
                if result == top:
                    self.save("top", top.isChecked())
                else:
                    self.save("through", through.isChecked())
                self.setVisible(visible)
            elif result == hide:
                self.toggle_hidden()
                self.flush_load()
                return
            elif result == home:
                self.recover()
        except RuntimeError as exc:
            QMessageBox.warning(self, "切换失败", str(exc))
        self.reset_motion()
        self.flush_load()

    def closeEvent(self, event):
        self.timer.stop()
        self.close_controls()
        if self.receiver:
            try:
                self.receiver.shutdown()
            except OSError:
                pass
        if self.watcher:
            self.poll.stop()
            self.watcher.stop()
        if self.tray:
            self.tray.hide()
        if self.settings:
            self.settings.sync()
        event.accept()
        QApplication.quit()


def run(root, skins, args):
    app = QApplication(["ds-KM-pet"])
    app.setQuitOnLastWindowClosed(False)
    instance = None
    if not (args.demo or args.smoke_test):
        instance = Instance(app)
        if not instance.acquire():
            return 0
        app.aboutToQuit.connect(instance.release)
    window = PetWindow(root, skins, args)
    if instance:
        instance.requested.connect(window.open_panel)
    if window.skin or args.demo or not window.tray:
        window.show()
    window.reset_motion()
    if instance:
        window.start_controls()
    if args.smoke_test:
        check_controls = not args.demo and not args.skin
        if check_controls:
            window.open_panel()
            window.panel.demo()
        def verify():
            frame = window.grab().toImage()
            valid = (window.isVisible() and window.paints > 1 and not frame.isNull()
                     and frame.pixelColor(0, 0).alpha() == 0
                     and frame.pixelColor(frame.width()//2, frame.height()//2).alpha() > 128)
            if check_controls:
                valid = (valid and window.panel.isVisible() and not window.panel.grab().isNull()
                         and all((root.parent/f"voice/{i}.wav").is_file() for i in (*range(12), "tap")))
            if sys.stdout:
                print("Qt", "demo" if args.demo else window.skin.id,
                      "paints", window.paints, "PASS" if valid else "FAIL")
            window.close()
            app.exit(0 if valid else 3)
        QTimer.singleShot(350, verify)
        QTimer.singleShot(5000, lambda: app.exit(4))
    return app.exec()

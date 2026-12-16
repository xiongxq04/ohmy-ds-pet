"""Transparent desktop pet. The demo uses only generated timing and geometry."""
from math import cos, sin
from time import monotonic
import sys

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QStyle, QSystemTrayIcon, QWidget

from .controller import Expression, Motion
from .settings import Settings
from .skins import Watcher, read_skin


def clock():
    return int(monotonic() * 1000)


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


class PetWindow(QWidget):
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
        self.tray = None
        self.receiver = None
        self.paused = self.menu_open = self.dragged = False
        self.press = None
        self.motion = Motion(clock())
        self.epoch = self.last_frame = clock()
        self.pose = (0, 0)
        self.gaze = (0, 0)
        self.demo_index = -1
        self.key_enabled = self.pref("keyboard", False)
        self.pointer = self.pref("pointer", False)
        self.paints = 0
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
            selected = args.skin or self.pref("skin", "whale")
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
            self.receiver.state_changed.connect(self.reset_motion)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.frame)
        if not self.test:
            self.watcher = Watcher(root, self)
            self.watcher.ready.connect(self.loaded)
            self.poll = QTimer(self)
            self.poll.timeout.connect(self.refresh)
            self.poll.start(1000)
            QApplication.instance().screenRemoved.connect(self.screen_removed)
        self.setToolTip("单击互动 · 拖动移动 · 滚轮缩放 · 右键菜单")

    def pref(self, name, default):
        if self.settings is None:
            return default
        return self.settings.get(name, default, self.width())

    def save(self, name, value):
        if self.settings is not None:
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
        source = QPixmap.fromImage(image)
        if source.isNull() or not source.hasAlphaChannel():
            raise RuntimeError(f"无法加载透明 PNG {skin.image}")
        self.skin, self.source, self.rig = skin, source, rig
        self.setWindowIcon(QIcon(source))
        if self.tray:
            self.tray.setIcon(self.windowIcon())
        if persist and not skin.warning:
            self.save("skin", skin.id)
        self.missing = 0
        if self.watcher and not self.hidden_by_user:
            self.show()
        if hasattr(self, "timer"):
            self.reset_motion()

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
            selected = self.args.skin or self.pref("skin", "whale")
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

    def running(self):
        blocked = self.receiver and (self.receiver.locked or self.receiver.suspended)
        return bool(self.args.demo or self.skin) and self.isVisible() and not (self.paused or self.menu_open or self.dragged or blocked)

    def reset_motion(self):
        self.motion = Motion(clock())
        self.last_frame = clock()
        self.face = Expression()
        self.pose = self.gaze = (0, 0)
        self.update()
        if self.receiver:
            try:
                self.receiver.enable(bool(self.running() and self.rig and self.key_enabled))
            except OSError as exc:
                self.key_enabled = False
                self.save("keyboard", False)
                QMessageBox.warning(self, "键盘响应失败", str(exc))
        if self.running() and (self.args.demo or self.rig):
            self.timer.start(16 if self.args.demo else 50)
        else:
            self.timer.stop()

    def beat(self):
        if self.running() and (self.rig or self.args.demo):
            self.motion.beat(clock())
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
                self.motion.beat(now)
            gaze = self.motion.look(360*cos(t/750), 240*sin(t/750), 240, dt)
        elif self.rig and self.pointer:
            point = QCursor.pos()
            w, h = self.rig.size
            scale = 226 / max(w, h)
            x, y = self.rig.center
            center = QPoint(round((120 + (x-w/2)*scale)*self.width()/240),
                            round((234 + (y-h)*scale)*self.width()/240))
            delta = point - self.mapToGlobal(center)
            gaze = self.motion.pointer(now, point.toTuple(), delta.x(), delta.y(),
                                       self.width()*226/240, dt)
        pose = self.motion.pose(now)
        gaze = tuple(round(x, 3) for x in gaze)
        face = self.motion.expression(now, dt, self.key_enabled or self.pointer)
        if (pose, gaze, face) != (self.pose, self.gaze, self.face):
            self.pose, self.gaze, self.face = pose, gaze, face
            self.update()
        active = (self.args.demo or any(pose) or face.lids != "open" or
                  self.motion.pending is not None or now-self.motion.moved < 250)
        if self.rig or self.args.demo or face.smile:
            interval = 100 if self.motion.asleep else 16 if active else 50
            if not self.timer.isActive() or self.timer.interval() != interval:
                self.timer.start(interval)
        else:
            self.timer.stop()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.scale(self.width()/240, self.height()/240)
        if self.rig:
            self.rig.paint(p, self.pose, self.gaze, self.face)
        elif self.args.demo:
            draw_demo(p, self.pose, self.gaze)
        elif self.skin:
            ratio = 228 / max(self.source.width(), self.source.height())
            w, h = self.source.width()*ratio, self.source.height()*ratio
            p.drawPixmap(QRectF(120-w/2, 234-h, w, h), self.source, QRectF(self.source.rect()))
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
        p.end()
        self.paints += 1

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.press = event.globalPosition().toPoint()
            self.origin = self.pos()
        elif event.button() == Qt.RightButton:
            self.menu(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event):
        if self.press is None:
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
        elif self.running():
            now = clock()
            self.motion.click(now)
            if self.rig and "smile" not in self.rig.layers:
                self.motion.blink(now)
            self.frame()

    def wheelEvent(self, event):
        self.resize_pet(self.width() + (12 if event.angleDelta().y() > 0 else -12))
        self.save("width", self.width())
        self.save("pos", self.pos())

    def tray_action(self, reason):
        if reason == QSystemTrayIcon.Context:
            self.menu(QCursor.pos())
        elif reason == QSystemTrayIcon.DoubleClick:
            self.recover()

    def recover(self):
        self.setWindowFlag(Qt.WindowTransparentForInput, False)
        self.hidden_by_user = False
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
            pointer = menu.addAction("视线跟随光标")
            pointer.setCheckable(True)
            pointer.setEnabled(bool(self.rig))
            pointer.setChecked(bool(self.rig and self.pointer))
        else:
            key = pointer = reload_action = None
        pause = menu.addAction("恢复互动" if self.paused else "暂停互动")
        top = menu.addAction("始终置顶")
        top.setCheckable(True)
        top.setChecked(bool(self.windowFlags() & Qt.WindowStaysOnTopHint))
        through = menu.addAction("鼠标穿透")
        through.setCheckable(True)
        through.setChecked(bool(self.windowFlags() & Qt.WindowTransparentForInput))
        through.setEnabled(bool(self.tray))
        hide = menu.addAction("隐藏" if self.isVisible() else "显示")
        hide.setEnabled(bool(self.tray))
        home = menu.addAction("回到主屏")
        menu.addSeparator()
        quit_action = menu.addAction("退出")
        result = menu.exec(point)
        self.menu_open = False
        try:
            if result is None:
                pass
            elif result == quit_action:
                self.close()
                return
            elif result in choices:
                self.choose(choices[result])
            elif result == reload_action:
                self.refresh(True)
            elif result == key:
                self.key_enabled = not self.key_enabled and QMessageBox.question(
                    self, "启用后台敲击反馈？",
                    "在其他程序输入（包括密码）时也会显示敲击特效。不会记录输入内容。可右键暂停。"
                ) == QMessageBox.Yes
                self.save("keyboard", self.key_enabled)
            elif result == pointer:
                self.pointer = not self.pointer
                self.save("pointer", self.pointer)
            elif result == pause:
                self.paused = not self.paused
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
                self.hidden_by_user = self.isVisible()
                self.setVisible(not self.hidden_by_user)
            elif result == home:
                self.recover()
        except RuntimeError as exc:
            QMessageBox.warning(self, "切换失败", str(exc))
        self.reset_motion()
        self.flush_load()

    def closeEvent(self, event):
        self.timer.stop()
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
    window = PetWindow(root, skins, args)
    if window.skin or args.demo or not window.tray:
        window.show()
    window.reset_motion()
    if args.smoke_test:
        def verify():
            frame = window.grab().toImage()
            valid = (window.isVisible() and window.paints > 1 and not frame.isNull()
                     and frame.pixelColor(0, 0).alpha() == 0
                     and frame.pixelColor(frame.width()//2, frame.height()//2).alpha() > 128)
            if sys.stdout:
                print("Qt", "demo" if args.demo else window.skin.id,
                      "paints", window.paints, "PASS" if valid else "FAIL")
            window.close()
            app.exit(0 if valid else 3)
        QTimer.singleShot(350, verify)
        QTimer.singleShot(5000, lambda: app.exit(4))
    return app.exec()

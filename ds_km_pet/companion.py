"""User choices, short-lived feedback and non-activating controls."""
from dataclasses import replace
from random import choice
from time import monotonic, localtime
from PySide6.QtCore import QTimer, Qt
from .app import project_root
from .panel import Floating, Panel
import json
import sys


def clock():
    return int(monotonic()*1000)


class Companion:
    def init_companion(self):
        self.panel = self.bar = self.bubble = None
        self.first = not self.test and not self.pref("welcome",False)
        self.speech_error = self.input_error = ""
        self.last_key = self.last_mouse = self.last_line = -10000
        self.hover_at = self.pressed_at = None
        self.petted = self.spoken = False
        self.actions_until = self.line_until = 0
        self.auto_hidden = False
        self.foreground = None
        self.next_check = self.last_sound = -10000
        self.mouse_error = self.sound_error = ""
        self.zones = self.pref("zones", not self.key_enabled)
        self.precise = self.zones and self.pref("precise",False)
        self.rebound = self.pref("rebound",True)
        self.key_labels = False
        self.line = -1
        self.lines = json.loads((project_root()/"voice/lines.json").read_text("utf8"))
        for key in ("decor","fixed","quiet","paused","speech","bubbles","buttons_link","clack","avoid"):
            setattr(self,key,self.pref(key,key == "bubbles"))
        if not self.test:
            self.bar = Floating(self,True)
            self.bubble = Floating(self)
            self.chrome = QTimer(self)
            self.chrome.timeout.connect(self.check_hover)
            self.chrome.start(75)

    def open_panel(self):
        if self.panel is None:
            self.panel = Panel(self)
        if self.bar:
            self.bar.hide()
        self.panel.showNormal()
        self.panel.raise_()
        self.panel.activateWindow()

    def start_controls(self):
        if self.first:
            if not self.settings.path.exists() and "gaze_enabled" not in self.settings.data and self.rig:
                self.option("pointer",True)
            self.open_panel()
            if self.rig and not self.key_enabled:
                QTimer.singleShot(400,self.panel,self.panel.demo)

    def option_state(self,key):
        if key == "keyboard":
            return self.key_enabled
        if key in ("through","top"):
            flag = Qt.WindowTransparentForInput if key == "through" else Qt.WindowStaysOnTopHint
            return bool(self.windowFlags() & flag)
        return getattr(self,key)

    def typing_mode(self, mode):
        self.zones = mode != 0
        self.precise = mode == 2 and self.can_target()
        if self.settings:
            self.settings.set("precise", self.precise)
        self.save("zones", self.zones)
        self.reset_motion(revoke=True)
        if self.panel:
            self.panel.refresh()

    def option(self,key,value):
        if key == "zones":
            self.typing_mode(int(value))
            return
        if key == "key_labels":
            self.key_labels = bool(value and self.targeting() and self.running())
            if self.key_labels and self.feedback.images is None:
                from .keycaps import label_images
                self.feedback.images = label_images(self.feedback.palette)
            self.feedback.labels.clear()
            self.update()
            if self.panel:
                self.panel.refresh()
            return
        if key == "through" and not self.tray:
            return
        if key in ("through","top"):
            visible = self.isVisible()
            flag = Qt.WindowTransparentForInput if key == "through" else Qt.WindowStaysOnTopHint
            self.setWindowFlag(flag,value)
            self.setVisible(visible)
        else:
            setattr(self,"key_enabled" if key == "keyboard" else key,value)
        self.save(key,value)
        if key == "keyboard":
            self.input_error = ""
        if key == "buttons_link":
            self.mouse_error = ""
        if key in ("keyboard","pointer","top","through","paused","quiet","buttons_link","rebound"):
            self.reset_motion(revoke=key=="keyboard" and not value)
        if key == "avoid":
            self.check_fullscreen()
        if key == "clack":
            self.sound_error = ""
            if value:
                self.tap_sound(clock())
            elif not self.speech:
                self.silence()
        if key == "speech":
            self.speech_error = ""
            if value and self.running():
                self.say(0,True)
            if not value:
                self.silence()
        if key == "bubbles" and not value and self.bubble:
            self.bubble.hide()
        if key == "decor":
            self.face = replace(self.face,accessory=value)
            self.update()
        if self.panel:
            self.panel.refresh()

    def toggle_pause(self):
        self.option("paused",not self.paused)

    def toggle_hidden(self):
        if self.tray:
            self.hidden_by_user = not self.hidden_by_user
            self.setVisible(not self.hidden_by_user and not self.auto_hidden)
            self.reset_motion()

    def check_fullscreen(self):
        covered = False
        if self.avoid and sys.platform == "win32" and not self.hidden_by_user:
            if self.foreground is None:
                from .fullscreen import Foreground
                self.foreground = Foreground()
            covered = self.foreground.covers(int(self.winId()))
        if covered != self.auto_hidden:
            self.auto_hidden = covered
            self.setVisible(not covered and not self.hidden_by_user and bool(self.skin))
            self.reset_motion()

    def save_size(self):
        self.save("width",self.width())
        self.save("pos",self.pos())

    def signal_state(self,key):
        if not self.rig:
            return "当前为静态插画，请到角色库切换"
        if key == "keyboard" and (self.input_error or not self.receiver):
            return self.input_error or "当前环境不支持后台键盘"
        if not self.option_state(key):
            return "开启后，桌宠跟着你的节奏敲键" if key=="keyboard" else "光标靠近桌宠时，眼睛和头部跟随"
        if not self.running():
            return "已暂停接收"
        if key == "keyboard":
            if not self.receiver.active:
                return "未连接，请重新开启"
            return "●  已收到按键" if clock()-self.last_key<900 else "已开启，试着按三下键"
        return "●  已感应到光标靠近" if clock()-self.last_mouse<900 else "已开启，试着把鼠标移到桌宠旁边"

    def silence(self):
        if getattr(self,"playing",False):
            import winsound
            winsound.PlaySound(None,0)
            self.playing = False

    def tap_sound(self, now):
        if not self.clack or self.test or not self.running() or now-self.last_sound < 80:
            return
        if sys.platform == "win32":
            import winsound
            self.last_sound = now
            try:
                winsound.PlaySound(str(project_root()/"voice/tap.wav"),
                                   winsound.SND_FILENAME | winsound.SND_ASYNC |
                                   winsound.SND_NODEFAULT | winsound.SND_NOSTOP)
                self.playing = True
            except RuntimeError:
                # SND_NOSTOP lets a spoken line finish without interruption.
                if not self.speech:
                    self.sound_error = "音效未播放，请检查音频设备"

    def say(self,index,force=False):
        now = clock()
        if self.test or not self.running() or (not force and now-self.last_line < 2400):
            return
        self.last_line = now
        self.line = index
        if self.bubbles:
            self.bubble.caption.setText(self.lines[index])
            self.line_until = now + 2150
            self.bubble.present()
        if self.speech and sys.platform == "win32":
            import winsound
            try:
                winsound.PlaySound(str(project_root()/f"voice/{index}.wav"),
                                   winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
                self.playing = True
            except RuntimeError:
                self.speech_error = "未能播放，请检查音频设备或语音文件"

    def react(self,mood):
        if self.running():
            now = clock()
            self.motion.react(now,mood)
            self.motion.click(now)
            self.frame()

    def touch(self):
        if self.running():
            self.react(choice(("happy","wink","stars","cool","shy")))
            self.say(choice((0,1,8,9,10)))

    def check_hover(self):
        now = clock()
        if self.avoid and now >= self.next_check and not (self.menu_open or self.dragged):
            self.next_check = now + 600
            self.check_fullscreen()
        if (not self.isVisible() or self.menu_open or self.dragged
                or (self.receiver and (self.receiver.locked or self.receiver.suspended))):
            self.bar.hide()
            self.bubble.hide()
            self.hover_at = None
            return
        if self.bubble.isVisible() and now >= self.line_until:
            self.bubble.hide()
        if self.press is not None and self.pressed_at is not None:
            if not self.petted and now-self.pressed_at >= 520 and self.running():
                self.petted = True
                self.react("pet")
                self.say(2,True)
            return
        hover = self.underMouse()
        if self.option_state("through"):
            hover = False
        if hover:
            if self.hover_at is None:
                self.hover_at = now
                self.spoken = False
            if self.running() and not self.spoken and now-self.hover_at >= 1150:
                self.spoken = True
                if now-self.last_line >= 9000:
                    hour = localtime().tm_hour
                    self.react("wink")
                    self.say(11 if hour >= 23 or hour < 5 else choice((0,1,6,7,10)))
            if now-self.hover_at >= 330:
                self.actions_until = now+550
        else:
            self.hover_at = None
        if self.bar.isVisible() and self.bar.underMouse():
            self.actions_until = now+550
        if (now < self.actions_until
                and not self.option_state("through") and not (self.panel and self.panel.isVisible())):
            self.bar.pause.setText("恢复" if self.paused else "暂停")
            self.bar.present()
            if self.bubble.isVisible():
                self.bubble.present()
        else:
            self.bar.hide()

    def mouse_subscription(self, enabled):
        if not self.receiver or self.receiver.mouse_active == enabled:
            return
        try:
            self.receiver.enable_mouse(enabled)
            self.mouse_error = ""
        except OSError:
            self.mouse_error = "鼠标同步失败，请重新开启"
            self.buttons_link = False
            self.save("buttons_link", False)

    def preview_beat(self, zone=None, target=None):
        if self.running() and self.rig:
            now = clock()
            # Only this timer-driven path may display canned keys without
            # opting into real key labels. Receiver callbacks bypass it.
            if self.sample_keys() and target in self.rig.caps:
                self.feedback.strike(now, target, True)
                self.motion.beat(now, zone, target)
            else:
                self.stroke(now, zone, target)
            self.tap_sound(now)
            self.frame()

    def preview_mouse(self):
        self.motion.mouse(clock(), 1)
        self.frame()

    def close_controls(self):
        self.silence()
        if self.bar:
            self.chrome.stop()
            self.bar.hide()
            self.bubble.hide()
        if self.panel:
            self.panel.hide()

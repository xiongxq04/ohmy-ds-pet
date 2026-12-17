"""The visible, keyboard-accessible alternative to the tray and pet menus."""
from PySide6.QtCore import Qt, QTimer, QSize, QRectF
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap, QLinearGradient, QPen
from PySide6.QtWidgets import (
    QWidget, QFrame, QPushButton, QHBoxLayout, QVBoxLayout, QGridLayout,
    QLabel, QSlider, QStackedWidget, QScrollArea, QToolButton, QButtonGroup, QMessageBox,
)
from .reactions import sparkle
from .hairpins import BRANDS, EMPTY, artwork, recommended


STYLE = """
QWidget { font: 13px "Microsoft YaHei UI"; color: #1c3051; }
QWidget#panel { background: #f5f8fe; }
QFrame#card {background:white; border: 1px solid #dee6f3; border-radius:18px;}
QLabel#title {font-size:20px; font-weight:bold;}
QLabel#name {font-size:21px; font-weight:bold;}
QLabel#hint {color:#536885; font-size:12px;}
QLabel#status {color:#1b658c; font-size:12px; font-weight:600;}
QLabel#row {font-size:14px; font-weight:600;}
QPushButton, QToolButton {background:white; border:1px solid #dce4f2; border-radius:10px;
 padding:7px 13px; font-weight:500;}
QPushButton:hover, QToolButton:hover {background:#edf3ff; border-color:#94acf3;}
QPushButton:focus, QToolButton:focus {border:1px solid #4672da;}
QPushButton:disabled {color:#8995ac; background:#eff3fa;}
QPushButton#primary {color:white; background:#2856d5; border:1px solid #2856d5; font-weight:bold;}
QPushButton#primary:hover {background:#173fb6;}
QPushButton#danger {color:#ae3446; background:#fff5f5; border-color:#f5d6db;}
QPushButton#danger:hover {background:#ffe6eb;}
QPushButton#tab {background:transparent; border:1px solid transparent; color:#516381; padding:7px 6px;}
QPushButton#tab:checked, QToolButton:checked {color:#214aba; background:#eaf1ff; font-weight:bold; border:1px solid #cbdcff;}
QToolButton {font-size:12px; padding:4px; border-radius:12px;}
QSlider::groove:horizontal {height:5px; background:#e2e9f6; border-radius:2px;}
QSlider::sub-page:horizontal {background:#4474ed; border-radius:2px;}
QSlider::handle:horizontal {width:15px; margin:-6px 0; border-radius:8px; background:#2856d5;}
QScrollArea, QScrollArea > QWidget > QWidget {background:transparent; border:0;}
QScrollBar:vertical {background:transparent; width:7px;}
QScrollBar::handle:vertical {background:#c4d3ea; border-radius:3px; min-height:24px;}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0;}
"""


def label(text, name="hint"):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setObjectName(name)
    return widget


def button(text, callback, name=""):
    widget = QPushButton(text)
    widget.setObjectName(name)
    widget.setCursor(Qt.PointingHandCursor)
    widget.clicked.connect(lambda: callback())
    return widget


class Switch(QPushButton):
    def __init__(self, title):
        super().__init__()
        self.setAccessibleName(title)
        self.setCheckable(True)
        self.setFixedSize(46, 28)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        if not self.isEnabled():
            p.setOpacity(.45)
        p.setBrush(QColor("#2856d5" if self.isChecked() else "#bac8dc"))
        if self.hasFocus():
            p.setPen(QPen(QColor("#183f89"), 1.5))
        p.drawRoundedRect(2, 2, 42, 24, 12, 12)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("white"))
        p.drawEllipse(23 if self.isChecked() else 5, 5, 18, 18)
        p.end()


class Stage(QWidget):
    def __init__(self, pet):
        super().__init__()
        self.pet = pet
        self.setFixedSize(242, 228)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("点一下，看看我的表情")

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.pet.touch()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.setPen(Qt.NoPen)
        wash = QLinearGradient(0, 0, 210, 230)
        wash.setColorAt(0, QColor("#d8eaff"))
        wash.setColorAt(1, QColor("#ebe6ff"))
        p.setBrush(wash)
        p.drawRoundedRect(self.rect(), 15, 15)
        p.setBrush(QColor(255,255,255,108))
        p.drawEllipse(34, 21, 174, 174)
        for x,y,r in ((28,54,8),(192,26,6),(212,66,11),(45,95,5),(22,153,4)):
            sparkle(p,x,y,r,"white")
        p.setBrush(QColor(81, 91, 174, 44))
        p.drawEllipse(QRectF(35,196,172,13))
        p.translate(17, 5)
        p.scale(208/240,208/240)
        self.pet.draw_pet(p)
        p.end()


class Panel(QWidget):
    def __init__(self, pet):
        super().__init__()
        self.pet = pet
        self.preview = False
        self.setWindowTitle("ds-KM-pet · 桌宠设置")
        self.setObjectName("panel")
        self.setStyleSheet(STYLE)
        self.setFixedSize(724, 548)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 17, 22, 17)
        outer.setSpacing(13)
        header = QHBoxLayout()
        self.title = label("桌宠小屋", "title")
        header.addWidget(self.title)
        header.addStretch()
        header.addWidget(label("关闭此窗口后，桌宠仍在运行"))
        outer.addLayout(header)
        main = QHBoxLayout()
        main.setSpacing(14)
        outer.addLayout(main, 1)
        left = QFrame()
        left.setObjectName("card")
        left.setFixedWidth(274)
        column = QVBoxLayout(left)
        column.setContentsMargins(16,16,16,16)
        column.setSpacing(6)
        self.stage = Stage(pet)
        column.addWidget(self.stage)
        self.name = label("", "name")
        self.mode = label("", "status")
        self.try_it = button("动作预览", self.demo)
        column.addStretch()
        for item in (self.name, self.mode, self.try_it):
            column.addWidget(item,0,Qt.AlignHCenter)
        column.addStretch()
        main.addWidget(left)
        right = QFrame()
        right.setObjectName("card")
        main.addWidget(right,1)
        content = QVBoxLayout(right)
        content.setContentsMargins(18,16,18,12)
        tabs = QHBoxLayout()
        tabs.setSpacing(2)
        self.group = QButtonGroup(self)
        self.stack = QStackedWidget()
        content.addLayout(tabs)
        content.addWidget(self.stack,1)
        self.switches = {}
        self.hints = {}
        for i,title in enumerate(("互动设置","角色库","桌面显示","陪伴偏好","发卡")):
            tab = button(title,lambda n=i:self.stack.setCurrentIndex(n),"tab")
            tab.setCheckable(True)
            self.group.addButton(tab, i)
            tab.setChecked(i == 0)
            tabs.addWidget(tab)
        main_page = QWidget()
        interaction = QScrollArea()
        interaction.setWidgetResizable(True)
        interaction.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        interaction.setWidget(main_page)
        self.stack.addWidget(interaction)
        box = QVBoxLayout(main_page)
        box.setContentsMargins(3,6,3,0)
        box.setSpacing(10)
        self.row(box,"keyboard","跟我打字","")
        privacy = label("密码也会触发动作，精准模式会显示按键位置。\n仅在本机处理，不保存按键内容。")
        privacy.setFixedHeight(43)
        box.addWidget(privacy)
        choices = QHBoxLayout()
        choices.addWidget(label("跟打方式","row"))
        self.modes = QButtonGroup(self)
        for i, name in enumerate(("节奏","分区","精准")):
            item = button(name,lambda mode=i:self.select_mode(mode),"tab")
            item.setCheckable(True)
            self.modes.addButton(item,i)
            choices.addWidget(item)
        box.addLayout(choices)
        self.layout_hint = label("")
        box.addWidget(self.layout_hint)
        self.labels_row = QWidget()
        labels = QVBoxLayout(self.labels_row)
        labels.setContentsMargins(0,0,0,0)
        self.row(labels,"key_labels","显示按键气泡","仅本次有效，暂停或隐藏后需重新开启")
        box.addWidget(self.labels_row)
        self.row(box,"pointer","靠近时跟随鼠标","")
        self.row(box,"buttons_link","近处点击与滚轮","靠近时同步左右键，分层键盘角色还会拨滚轮")
        self.row(box,"clack","机械键盘音效","跟打时轻响，开启时试听")
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.stack.addWidget(self.scroll)
        self.listed = None
        self.stack.currentChanged.connect(self.refresh)
        desk = QWidget()
        self.stack.addWidget(desk)
        box = QVBoxLayout(desk)
        box.setContentsMargins(3,9,3,0)
        self.size_text = label("", "row")
        self.size_text.setFixedHeight(25)
        box.addWidget(self.size_text)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(70,160)
        self.slider.setAccessibleName("桌宠大小")
        self.slider.valueChanged.connect(self.resize_pet)
        self.slider.sliderReleased.connect(pet.save_size)
        box.addWidget(self.slider)
        self.row(box,"top","始终置顶","让桌宠显示在其他窗口上方")
        self.row(box,"fixed","锁定位置","防止误拖和滚轮缩放")
        self.row(box,"through","鼠标穿透","再次启动程序可找回设置")
        self.row(box,"decor","星光皇冠","为互动角色戴上一顶小皇冠")
        box.addWidget(button("找回桌宠并取消穿透", pet.recover))
        preferences = QWidget()
        self.stack.addWidget(preferences)
        box = QVBoxLayout(preferences)
        self.row(box,"bubbles","对话气泡","轻点、摸头和停留时显示短句")
        self.row(box,"speech","中文语音","本地合成语音，开启时试听一句")
        self.row(box,"quiet","减少动效","减少歪头、起伏和待机动作")
        self.row(box,"rebound","停手抬头","停手后轻轻抬头，再自然回正")
        self.row(box,"avoid","全屏避让","同屏全屏时收起并静音，结束后恢复")
        self.stack.addWidget(self.hairpin_page())
        footer = QHBoxLayout()
        self.exit = button("退出程序",pet.close,"danger")
        self.hide_pet = button("",pet.toggle_hidden)
        self.pause = button("",pet.toggle_pause)
        self.done = button("返回桌面", self.close, "primary")
        for item in (self.exit, self.hide_pet, self.pause):
            footer.addWidget(item)
        footer.addStretch()
        footer.addWidget(self.done)
        outer.addLayout(footer)
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.refresh)
        self.refresh()

    def hairpin_page(self):
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(3, 10, 3, 3)
        box.addWidget(label("两侧可自由搭配，每个角色单独保存。"))
        self.pin_tiles = {}
        for side, title in enumerate(("画面左侧", "画面右侧")):
            box.addStretch()
            box.addWidget(label(title, "row"))
            row = QHBoxLayout()
            row.setSpacing(5)
            for key, name in [*BRANDS.items(), ("", "不戴")]:
                tile = QToolButton()
                tile.setText(name)
                tile.setAccessibleName(title + " " + name)
                tile.setCheckable(True)
                tile.setCursor(Qt.PointingHandCursor)
                tile.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
                tile.setFixedSize(78, 81)
                if key:
                    icon = QPixmap.fromImage(artwork(key, side))
                    tile.setIcon(QIcon(icon))
                    tile.setIconSize(QSize(66, 41))
                    if icon.isNull():
                        tile.setEnabled(False)
                        tile.setToolTip("发卡图片缺失")
                tile.clicked.connect(lambda checked=False, i=side, k=key: self.pick_pin(i, k))
                row.addWidget(tile)
                self.pin_tiles[side, key] = tile
            box.addLayout(row)
        box.addStretch()
        actions = QHBoxLayout()
        actions.addWidget(button("交换左右", lambda: self.pet.wear(self.pet.pins[::-1])))
        actions.addWidget(button("全部摘下", lambda: self.pet.wear(EMPTY)))
        actions.addWidget(button("恢复默认", lambda: self.pet.wear(recommended(self.pet.skin.id))))
        box.addLayout(actions)
        return page

    def pick_pin(self, side, brand):
        pins = list(self.pet.pins)
        pins[side] = brand
        self.pet.wear(pins)

    def select_mode(self,mode):
        if self.pet.targeting() and mode == 2:
            return
        if mode == 2 and not self.pet.targeting() and QMessageBox.question(
                self,"开启精准跟打？","即使关闭气泡，亮键与手指也会显示具体按键位置，"
                "包括密码和验证码。共享屏幕时建议使用「仅跟节奏」。",
                QMessageBox.Yes | QMessageBox.No,QMessageBox.No) != QMessageBox.Yes:
            self.refresh()
            return
        self.pet.typing_mode(mode)

    def toggle_labels(self,on):
        if on and QMessageBox.question(
                self,"本次显示按键气泡？","其他窗口输入的密码、验证码也可能被旁人看到。"
                "仅在本机短暂显示，不保存按键历史。可右键切换「仅跟节奏」。",
                QMessageBox.Yes | QMessageBox.No,QMessageBox.No) != QMessageBox.Yes:
            self.refresh()
            return
        self.pet.option("key_labels",on)

    def row(self, layout, key, title, hint):
        line = QHBoxLayout()
        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(label(title,"row"))
        self.hints[key] = label(hint)
        text.addWidget(self.hints[key])
        line.addLayout(text,1)
        switch = self.switches[key] = Switch(title)
        switch.clicked.connect(self.toggle_labels if key=="key_labels" else lambda on:self.pet.option(key,on))
        line.addWidget(switch)
        layout.addLayout(line,1)

    def wardrobe(self):
        view = QWidget()
        grid = QGridLayout(view)
        grid.setContentsMargins(0,3,3,4)
        grid.setSpacing(6)
        self.tiles = {}
        row = 0
        for live, title in [(True,"互动角色  ·  可跟打和追视"), (False,"静态插画  ·  选择后暂停键鼠联动")]:
            grid.addWidget(label(title,"status"),row,0,1,3)
            row += 1
            options = [s for s in self.pet.skins if s.interactive == live]
            for j, skin in enumerate(options):
                tile = QToolButton()
                tile.setCheckable(True)
                tile.setCursor(Qt.PointingHandCursor)
                tile.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
                icon = (QPixmap.fromImage(skin.thumbnail) if skin.thumbnail is not None
                        else QPixmap(str(skin.image)).scaled(132,132,Qt.KeepAspectRatio,Qt.SmoothTransformation))
                tile.setIcon(QIcon(icon))
                tile.setIconSize(QSize(66,66))
                tile.setText(skin.label.split(" · ")[1][:7])
                tile.setToolTip(skin.title)
                tile.setFixedSize(104,99)
                tile.clicked.connect(lambda checked=False,s=skin:self.pet.choose(s))
                grid.addWidget(tile,row+j//3,j%3)
                self.tiles[skin.id] = tile
            row += (len(options)+2)//3
        grid.addWidget(button("重新加载角色",lambda:self.pet.refresh(True)),row,0,1,3)
        grid.setRowStretch(row+1,1)
        self.scroll.setWidget(view)
        self.listed = self.pet.skins

    def resize_pet(self, value):
        self.pet.resize_pet(round(value*2.4))
        if not self.slider.isSliderDown():
            self.pet.save_size()
        self.refresh()

    def refresh(self):
        w = self.pet
        live = bool(w.rig)
        self.stack.widget(4).setEnabled(bool(w.skin))
        for (side, key), tile in self.pin_tiles.items():
            tile.setChecked(w.pins[side] == key)
        if self.stack.currentIndex() == 1:
            if self.listed != w.skins:
                self.wardrobe()
            for key,tile in self.tiles.items():
                tile.setChecked(bool(w.skin and key == w.skin.id))
        if self.windowIcon().cacheKey() != w.windowIcon().cacheKey():
            self.setWindowIcon(w.windowIcon())
        self.title.setText("初次见面，选好互动方式吧" if w.first else "桌宠小屋")
        self.name.setText(w.skin.label.split(" · ")[1][:12] if w.skin else "等待角色")
        self.mode.setText(w.status[:16] if w.status else
                          "全屏避让中" if w.auto_hidden else
                          "已隐藏" if w.hidden_by_user else "已暂停" if w.paused else
                          "示例键预览中" if w.sample_keys() else "动作预览中" if self.preview else
                          "单击互动   ·   长按摸头" if live else "静态插画   ·   仅触摸互动")
        self.try_it.setText("预览键鼠动作" if w.has_desk() else "预览跟打与表情" if live else "换成互动角色")
        self.try_it.setEnabled(not self.preview and (not live or w.running()))
        self.pause.setText("恢复互动" if w.paused else "暂停互动")
        self.hide_pet.setText("显示桌宠" if w.hidden_by_user else "隐藏桌宠")
        self.hide_pet.setEnabled(bool(w.tray))
        self.done.setText("开始陪伴" if w.first else "收起设置")
        self.size_text.setText(f"桌宠大小    {round(w.width()/2.4)}%")
        self.slider.blockSignals(True)
        self.slider.setValue(round(w.width()/2.4))
        self.slider.blockSignals(False)
        for key,sw in self.switches.items():
            enabled = (key not in ("keyboard","pointer","decor","buttons_link","clack") or live)
            if key == "rebound":
                enabled = w.has_desk() and not w.quiet
            if key == "key_labels":
                enabled = w.targeting() and w.running()
            if key == "keyboard":
                enabled &= bool(w.receiver)
            if key == "through":
                enabled &= bool(w.tray)
            sw.setEnabled(enabled)
            sw.setChecked(w.option_state(key))
        self.hints["keyboard"].setText(w.signal_state("keyboard"))
        self.hints["pointer"].setText(w.signal_state("pointer"))
        self.modes.button(2 if w.targeting() else int(w.zones and w.has_desk())).setChecked(True)
        for i in range(3):
            self.modes.button(i).setEnabled(w.can_target() if i==2 else w.has_desk())
        self.layout_hint.setText("精准按美式 QWERTY 主键区显示，其他键回退" if w.can_target()
                                 else "键位素材不可用" if w.has_desk() else "该角色没有独立键盘")
        self.labels_row.setVisible(w.can_target())
        self.hints["key_labels"].setText("仅本次有效，暂停或隐藏后需重新开启" if w.targeting()
                                         else "选择「精准」可开启，预览只显示示例键")
        self.hints["buttons_link"].setText(w.mouse_error or ("靠近时同步左右键和滚轮" if w.has_desk() else "靠近时同步鼠标左右键"))
        self.hints["clack"].setText(w.sound_error or "跟打时轻响，开启时试听")
        self.hints["speech"].setText(w.speech_error or "本地合成语音，开启时试听一句")

    def demo(self):
        if not self.pet.rig:
            self.group.button(1).click()
            return
        if not self.isVisible() or self.preview or not self.pet.running():
            return
        # Clear real strokes, including pending hand targets, before the sample.
        self.pet.reset_motion()
        self.preview = True
        self.refresh()
        w = self.pet
        motion = w.motion
        def pulse(zone,target):
            if self.preview and w.running() and motion is w.motion:
                w.preview_beat(zone,target)
        samples = ((0,30),(0,31),(4,38),(6,57),(5,28),(5,14)) if w.can_target() else (
            (0,None),(2,None),(4,None),(5,None),(1,None),(6,None))
        for t, (zone,target) in zip((0,245,490,660,830,1000),samples):
            QTimer.singleShot(t,self,lambda z=zone,k=target:pulse(z,k))
        def mouse():
            if self.preview and w.running() and motion is w.motion:
                w.preview_mouse()
        if w.has_desk():
            QTimer.singleShot(1460, self, mouse)
        def finish():
            if motion is not w.motion:
                return
            if self.preview and motion is w.motion and w.running():
                w.react("stars")
            self.preview = False
            self.refresh()
        QTimer.singleShot(2050 if w.has_desk() else 1240, self, finish)

    def showEvent(self, event):
        self.refresh()
        self.refresh_timer.start(150)

    def hideEvent(self, event):
        self.preview = False
        self.refresh_timer.stop()

    def closeEvent(self, event):
        if self.pet.first:
            self.pet.first = False
            self.pet.save("welcome",True)
        event.accept()


class Floating(QWidget):
    def __init__(self, pet, actions=False):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                         Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setStyleSheet(STYLE)
        self.pet = pet
        line = QHBoxLayout(self)
        line.setContentsMargins(3,3,3,3)
        line.setSpacing(2)
        if actions:
            line.addWidget(button("设置", pet.open_panel))
            self.pause = button("暂停", pet.toggle_pause)
            line.addWidget(self.pause)
            line.addWidget(button("退出", pet.close, "danger"))
        else:
            self.setWindowFlag(Qt.WindowTransparentForInput)
            self.badge = QLabel()
            self.badge.setFixedSize(34,34)
            line.addWidget(self.badge)
            self.caption = label("", "row")
            self.caption.setContentsMargins(11,4,11,5)
            line.addWidget(self.caption)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#b1c6e8"),1))
        p.setBrush(QColor("#f8fbff"))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),13,13)
        p.end()

    def present(self):
        if hasattr(self,"badge") and self.pet.skin:
            self.badge.setPixmap(self.pet.source.scaled(34,34,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        self.adjustSize()
        area = self.pet.screen().availableGeometry()
        g = self.pet.geometry()
        x = max(area.left(),min(g.center().x()-self.width()//2,area.right()-self.width()))
        y = g.top()-self.height()+5
        if y < area.top():
            y = min(area.bottom()-self.height(), g.bottom()-3)
        if hasattr(self,"caption") and self.pet.bar.isVisible():
            bar = self.pet.bar.geometry()
            y = bar.top() - self.height() - 4
            if y < area.top():
                y = min(area.bottom()-self.height(),bar.bottom()+4)
        self.move(x,y)
        self.show()

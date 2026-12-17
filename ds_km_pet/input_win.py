"""Convert Windows raw input to a pulse, never text. No persistent input data."""
import ctypes as C
from ctypes import wintypes as W

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget
from .keycaps import LABELS


class Device(C.Structure):
    _fields_ = [("page", W.USHORT), ("usage", W.USHORT), ("flags", W.DWORD), ("target", W.HWND)]


class Header(C.Structure):
    _fields_ = [("kind", W.DWORD), ("size", W.DWORD), ("device", W.HANDLE), ("param", W.WPARAM)]


class Packet(C.Structure):
    _fields_ = [("header", Header), ("scan", W.USHORT), ("flags", W.USHORT),
                ("reserved", W.USHORT), ("vk", W.USHORT), ("message", W.UINT), ("extra", W.ULONG)]


class MousePacket(C.Structure):
    _fields_ = [("header", Header), ("flags", W.USHORT), ("padding", W.USHORT),
                ("buttons", W.USHORT), ("wheel", C.c_short), ("raw", W.DWORD),
                ("x", W.LONG), ("y", W.LONG), ("extra", W.ULONG)]


def keyboard_zone(scan, extended):
    """Six broad physical columns and the thumb bar. Unknown layouts use rhythm."""
    if extended:
        return 5 if scan in (28, 53, 71, 72, 73, 75, 77, 79, 80, 81, 82, 83) else -1
    if scan == 57:
        return 6
    if scan in (1, 15, 29, 41, 42, 56, 58):
        return 0
    if scan in (14, 28, 54) or 69 <= scan <= 83:
        return 5
    for first, last in ((2, 13), (16, 27), (30, 40), (44, 53), (59, 68)):
        if first <= scan <= last:
            return (0, 0, 1, 1, 2, 3, 3, 4, 4, 5, 5, 5)[scan-first]
    return -1


class Receiver(QWidget):
    pulse = Signal(int)
    target = Signal(int, int)
    disconnected = Signal()
    button = Signal(int)
    state_changed = Signal()

    def __init__(self):
        super().__init__()
        self.down = set()
        self.active = self.locked = self.suspended = False
        self.mouse_active = self.zoned = False
        self.precise = False
        self.hwnd = int(self.winId())
        self.user = C.WinDLL("user32", use_last_error=True)
        self.user.GetForegroundWindow.restype = W.HWND
        self.user.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
        self.user.GetKeyboardLayout.restype = W.HANDLE
        self.user.RegisterRawInputDevices.argtypes = [C.POINTER(Device), W.UINT, W.UINT]
        self.user.GetRawInputData.argtypes = [W.HANDLE, W.UINT, C.c_void_p, C.POINTER(W.UINT), W.UINT]
        self.wts = C.WinDLL("wtsapi32")
        self.subscribed = bool(self.wts.WTSRegisterSessionNotification(W.HWND(self.hwnd), 0))

    def enable(self, enabled):
        if enabled == self.active:
            return
        self._register(6, enabled)
        self.down.clear()
        self.active = enabled

    def enable_mouse(self, enabled):
        if enabled != self.mouse_active:
            self._register(2, enabled)
            self.mouse_active = enabled

    def _register(self, usage, enabled):
        if enabled and not self.subscribed:
            raise OSError("无法订阅锁屏通知，输入响应未开启")
        device = Device(1, usage, 0x2100 if enabled else 1, self.hwnd if enabled else None)
        if not self.user.RegisterRawInputDevices(C.byref(device), 1, C.sizeof(device)):
            raise C.WinError(C.get_last_error())

    def shutdown(self):
        try:
            try:
                self.enable_mouse(False)
            finally:
                self.enable(False)
        finally:
            if self.subscribed:
                self.wts.WTSUnRegisterSessionNotification(W.HWND(self.hwnd))
                self.subscribed = False

    def supported_layout(self):
        # Query only the layout, never titles, modifiers, text or IME data.
        hwnd = self.user.GetForegroundWindow()
        thread = self.user.GetWindowThreadProcessId(hwnd, None) if hwnd else 0
        layout = (self.user.GetKeyboardLayout(thread) or 0) if thread else 0
        return layout & 0xffffffff == 0x04090409 or layout & 0xffff in (0x0804,0x0404,0x0c04,0x1004)

    def accept(self, packet):
        if not self.active or packet.header.kind != 1 or packet.vk == 255:
            return
        token = (packet.header.device, packet.scan or -packet.vk, packet.flags & 6)
        if packet.flags & 1:
            self.down.discard(token)
        elif token not in self.down:
            self.down.add(token)
            zone = keyboard_zone(packet.scan, packet.flags & 6) if self.zoned else -1
            if (self.precise and self.zoned and not packet.flags & 6
                    and packet.scan in LABELS and self.supported_layout()):
                self.target.emit(zone, packet.scan)
            else:
                self.pulse.emit(zone)

    def accept_mouse(self, packet):
        if not self.mouse_active or packet.header.kind != 0:
            return
        if packet.buttons & 1:
            self.button.emit(1)
        if packet.buttons & 4:
            self.button.emit(2)
        if packet.buttons & 0x400 and packet.wheel:
            self.button.emit(3 if packet.wheel > 0 else 4)

    def nativeEvent(self, event_type, message):
        msg = W.MSG.from_address(int(message))
        if msg.message == 0x00FF and (self.active or self.mouse_active):  # WM_INPUT
            packet = MousePacket()  # room for the larger of the two payloads
            size = W.UINT(C.sizeof(packet))
            read = self.user.GetRawInputData(msg.lParam, 0x10000003, C.byref(packet),
                                            C.byref(size), C.sizeof(Header))
            if read in (C.sizeof(Packet), C.sizeof(MousePacket)) and packet.header.kind == 1:
                self.accept(Packet.from_buffer(packet))
            elif read == C.sizeof(packet) and packet.header.kind == 0:
                self.accept_mouse(packet)
        elif msg.message == 0xFE and msg.wParam == 2:
            self.down = {k for k in self.down if k[0] != msg.lParam}
            self.disconnected.emit()
        elif msg.message == 0x02B1 and msg.wParam in (7, 8):
            self.locked = msg.wParam == 7
            self.state_changed.emit()
        elif msg.message == 0x218 and msg.wParam in (4, 7, 18):
            self.suspended = msg.wParam == 4
            self.state_changed.emit()
        return False, 0

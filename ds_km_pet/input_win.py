"""Convert Windows raw input to a pulse, never text. No persistent input data."""
import ctypes as C
from ctypes import wintypes as W

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget


class Device(C.Structure):
    _fields_ = [("page", W.USHORT), ("usage", W.USHORT), ("flags", W.DWORD), ("target", W.HWND)]


class Header(C.Structure):
    _fields_ = [("kind", W.DWORD), ("size", W.DWORD), ("device", W.HANDLE), ("param", W.WPARAM)]


class Packet(C.Structure):
    _fields_ = [("header", Header), ("scan", W.USHORT), ("flags", W.USHORT),
                ("reserved", W.USHORT), ("vk", W.USHORT), ("message", W.UINT), ("extra", W.ULONG)]


class Receiver(QWidget):
    pulse = Signal()
    state_changed = Signal()

    def __init__(self):
        super().__init__()
        self.down = set()
        self.active = self.locked = self.suspended = False
        self.hwnd = int(self.winId())
        self.user = C.WinDLL("user32", use_last_error=True)
        self.user.RegisterRawInputDevices.argtypes = [C.POINTER(Device), W.UINT, W.UINT]
        self.user.GetRawInputData.argtypes = [W.HANDLE, W.UINT, C.c_void_p, C.POINTER(W.UINT), W.UINT]
        self.wts = C.WinDLL("wtsapi32")
        self.subscribed = bool(self.wts.WTSRegisterSessionNotification(W.HWND(self.hwnd), 0))

    def enable(self, enabled):
        if enabled == self.active:
            return
        if enabled and not self.subscribed:
            raise OSError("无法订阅锁屏通知，键盘响应未开启")
        device = Device(1, 6, 0x2100 if enabled else 1, self.hwnd if enabled else None)
        self.down.clear()
        if not self.user.RegisterRawInputDevices(C.byref(device), 1, C.sizeof(device)):
            raise C.WinError(C.get_last_error())
        self.active = enabled

    def shutdown(self):
        try:
            self.enable(False)
        finally:
            if self.subscribed:
                self.wts.WTSUnRegisterSessionNotification(W.HWND(self.hwnd))
                self.subscribed = False

    def accept(self, packet):
        if not self.active or packet.header.kind != 1 or packet.vk == 255:
            return
        token = (packet.header.device, packet.scan or -packet.vk, packet.flags & 6)
        if packet.flags & 1:
            self.down.discard(token)
        elif token not in self.down:
            self.down.add(token)
            self.pulse.emit()

    def nativeEvent(self, event_type, message):
        msg = W.MSG.from_address(int(message))
        if msg.message == 0x00FF and self.active:  # WM_INPUT
            packet = Packet()
            size = W.UINT(C.sizeof(packet))
            read = self.user.GetRawInputData(msg.lParam, 0x10000003, C.byref(packet),
                                            C.byref(size), C.sizeof(Header))
            if read == C.sizeof(packet):
                self.accept(packet)
        elif msg.message == 0xFE and msg.wParam == 2:
            self.down = {k for k in self.down if k[0] != msg.lParam}
        elif msg.message == 0x02B1 and msg.wParam in (7, 8):
            self.locked = msg.wParam == 7
            self.state_changed.emit()
        elif msg.message == 0x218 and msg.wParam in (4, 7, 18):
            self.suspended = msg.wParam == 4
            self.state_changed.emit()
        return False, 0

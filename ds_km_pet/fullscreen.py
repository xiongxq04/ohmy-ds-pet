"""Check foreground geometry on the pet's monitor without reading window titles."""
import ctypes as C
from ctypes import wintypes as W


class Monitor(C.Structure):
    _fields_ = [("size", W.DWORD), ("rect", W.RECT), ("work", W.RECT), ("flags", W.DWORD)]


def covers_screen(rect, screen):
    return (rect.left <= screen.left and rect.top <= screen.top and
            rect.right >= screen.right and rect.bottom >= screen.bottom)


class Foreground:
    def __init__(self):
        user = self.user = C.WinDLL("user32")
        user.GetForegroundWindow.restype = W.HWND
        user.GetShellWindow.restype = W.HWND
        user.MonitorFromWindow.argtypes = [W.HWND, W.DWORD]
        user.MonitorFromWindow.restype = W.HANDLE
        user.GetMonitorInfoW.argtypes = [W.HANDLE, C.POINTER(Monitor)]
        user.GetWindowRect.argtypes = [W.HWND, C.POINTER(W.RECT)]
        user.GetClassNameW.argtypes = [W.HWND, W.LPWSTR, C.c_int]

    def covers(self, window):
        u = self.user
        hwnd = u.GetForegroundWindow()
        if not hwnd or hwnd in (window, u.GetShellWindow()):
            return False
        name = C.create_unicode_buffer(64)
        u.GetClassNameW(hwnd, name, len(name))
        if name.value in ("WorkerW", "Progman", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            return False
        info = Monitor()
        info.size = C.sizeof(info)
        rect = W.RECT()
        monitor = u.MonitorFromWindow(window, 2)
        return bool(u.GetMonitorInfoW(monitor, C.byref(info)) and
                    u.GetWindowRect(hwnd, C.byref(rect)) and covers_screen(rect, info.rect))

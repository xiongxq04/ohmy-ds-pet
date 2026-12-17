"""One app per local preferences directory. Only a wake-up signal crosses processes."""
import os
from pathlib import Path
from PySide6.QtCore import QLockFile, QObject, Signal, QTimer


class Instance(QObject):
    requested = Signal()

    def __init__(self, parent, folder=None):
        super().__init__(parent)
        directory = folder or Path(os.environ.get("LOCALAPPDATA",Path.home()))/"ds-KM-pet"
        self.notice = directory/"show-panel.request"
        self.lock = QLockFile(str(directory/"app.lock"))
        self.lock.setStaleLockTime(0)
        self.poll = QTimer(self)
        self.poll.timeout.connect(self.activate)

    def acquire(self):
        try:
            self.notice.parent.mkdir(parents=True,exist_ok=True)
        except OSError:
            # Do not block the UI when preferences cannot be written.
            return True
        if self.lock.tryLock(0):
            self.poll.start(200)
            return True
        if self.lock.error() != QLockFile.LockFailedError:
            return True
        try:
            self.notice.touch(exist_ok=False)
        except FileExistsError:
            pass
        return False

    def activate(self):
        try:
            if not self.notice.exists():
                return
            self.notice.unlink()
        except OSError:
            return
        self.requested.emit()

    def release(self):
        self.poll.stop()
        if self.lock.isLocked():
            self.lock.unlock()

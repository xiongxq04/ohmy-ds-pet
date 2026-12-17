"""Windows process costs with synthetic pointer paths, no real input or user settings."""
import argparse
from contextlib import ExitStack
from itertools import cycle
import ctypes as C
import json
import math
import os
from pathlib import Path
import tempfile
from time import perf_counter, process_time

from PySide6.QtCore import QEventLoop, QPoint, QTimer, Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontDatabase
from ds_km_pet.input_win import keyboard_zone
from ds_km_pet import qt_window
from ds_km_pet.app import project_root
from ds_km_pet.instance import Instance
from ds_km_pet.skins import catalog
from .reports import new_report


class Memory(C.Structure):
    # PROCESS_MEMORY_COUNTERS_EX
    _fields_ = [("size", C.c_uint32), ("faults", C.c_uint32)] + [
        (key, C.c_size_t) for key in (
            "peak_ws", "working_set", "peak_pool", "pool", "peak_nonpaged",
            "nonpaged", "pagefile", "peak_pagefile", "private")]


def memory():
    m = Memory()
    m.size = C.sizeof(m)
    if not C.windll.psapi.GetProcessMemoryInfo(C.c_void_p(-1), C.byref(m), m.size):
        raise C.WinError()
    return {key + "_MiB": round(getattr(m, key) / 2**20, 1)
            for key in ("working_set", "private", "peak_ws")}


def run(folder, args, stack):
    os.environ.update(QT_QPA_PLATFORM="offscreen", LOCALAPPDATA=folder)
    prefs = Path(folder) / "ds-KM-pet"
    prefs.mkdir()
    (prefs/"settings.json").write_text(json.dumps(dict(schema=1, introduced=True,
        gaze_enabled=True, keyboard_enabled=False, mouse_clicks=False)), encoding="utf8")
    app = QApplication([])
    for name in ("segoeui.ttf", "segoeuib.ttf", "seguisym.ttf"):
        QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"])/"Fonts"/name))
    app.setQuitOnLastWindowClosed(False)
    instance = Instance(app)
    if not instance.acquire():
        raise RuntimeError("Unable to isolate settings")
    stack.callback(instance.release)
    root = project_root() / "assets"
    if args.fixed_skins:
        # Exercise the same timer policy as a single-file build, still from source.
        stack.callback(setattr, qt_window, "embedded_root", qt_window.embedded_root)
        qt_window.embedded_root = lambda: root.parent
    w = qt_window.PetWindow(root, catalog(root)[0], argparse.Namespace(
        skin=args.skin, demo=False, smoke_test=False))
    stack.callback(w.close)
    if w.poll.isActive() == args.fixed_skins or not w.rig or w.skin.id != args.skin:
        raise RuntimeError("Unexpected skin or directory scanning policy")
    w.show()
    w.reset_motion()
    output = new_report() / "resources.json"
    data = dict(skin=w.skin.id, cpus=os.cpu_count(), scale=w.devicePixelRatioF(),
                backend=app.platformName(), scan_skins=w.poll.isActive(), results=[])

    class Cursor:
        @staticmethod
        def pos():
            t = perf_counter() * 5
            distance = {"far": 500, "near": 75}.get(mode, 0)
            if mode == "mixed":
                phase = (perf_counter()-epoch) % 12
                # Overlap typing, mouse reach, wheel and return to space.
                distance = 75 if 4 <= phase < 10 else 500
            x = round(distance * math.cos(t)) if distance else -600
            y = round(distance * math.sin(t))
            return w.mapToGlobal(QPoint(120 + x, 108 + y))

    stack.callback(setattr, qt_window, "QCursor", qt_window.QCursor)
    qt_window.QCursor = Cursor
    keys = QTimer(w)
    keys.setTimerType(Qt.PreciseTimer)
    samples = cycle((30,31,38,28,36,32,34,57))
    def pulse():
        if mode == "mixed":
            phase = (perf_counter()-epoch) % 12
            if phase >= 6:
                if 7 <= phase < 7.125:
                    w.motion.mouse(qt_window.clock(),1)
                if 8 <= phase < 8.125:
                    w.motion.mouse(qt_window.clock(),3)
                if 9 <= phase < 9.125:
                    w.beat(6,57)
                return
        key = next(samples)
        w.beat(keyboard_zone(key,0), key if w.targeting() else None)
    keys.timeout.connect(pulse)
    loop = QEventLoop()
    deadline = QTimer(w)
    deadline.setSingleShot(True)
    deadline.setTimerType(Qt.PreciseTimer)
    deadline.timeout.connect(loop.quit)
    modes = ["idle", "far", "near", "typing"]
    if args.compare:
        if not w.can_target():
            raise RuntimeError("Precision layout is unavailable")
        modes.extend(("precise","labels"))
    modes.append("paused")
    if args.scenario:
        modes = [args.scenario]
        data["samples"] = []
        def sample():
            data["samples"].append(dict(elapsed=round(perf_counter()-epoch,2),
                                         paints=w.paints, **memory()))
            output.write_text(json.dumps(data,indent=2), encoding="utf8")
        sampler = QTimer(w)
        sampler.timeout.connect(sample)
        sampler.start(30000)
    for mode in modes * args.rounds:
        epoch = perf_counter()
        if w.paused:
            w.toggle_pause()
        if mode in ("typing","precise","labels","mixed"):
            w.typing_mode(1 if mode=="typing" else 2)
            w.option("key_labels",mode in ("labels","mixed"))
            keys.start(125)
        elif mode == "paused":
            keys.stop()
            w.toggle_pause()
        QTimer.singleShot(2000, loop.quit)
        loop.exec()
        start, cpu, paints = perf_counter(), process_time(), w.paints
        deadline.start(round(args.seconds * 1000))
        loop.exec()
        if not w.isVisible() or (mode != "paused" and w.paints == paints):
            raise RuntimeError("Pet stopped unexpectedly")
        elapsed = perf_counter() - start
        core = 100 * (process_time() - cpu) / elapsed
        result = dict(mode=mode, seconds=round(elapsed, 2), cpu_pct=round(core/os.cpu_count(), 3),
                      one_core_pct=round(core, 2), paints_per_s=round((w.paints-paints)/elapsed, 2),
                      **memory())
        print(result, flush=True)
        data["results"].append(result)
        output.write_text(json.dumps(data, indent=2), encoding="utf8")
        keys.stop()
        if mode=="labels":
            w.typing_mode(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=15)
    parser.add_argument("--compare",action="store_true",help="Include precise and label rendering")
    parser.add_argument("--rounds",type=int,default=1)
    parser.add_argument("--scenario",choices=("idle","mixed"),
                        help="One endurance run, recording memory every 30 seconds")
    parser.add_argument("--fixed-skins", action="store_true",
                        help="Simulate the single-file build's fixed skin directory")
    parser.add_argument("--skin", choices=["whale_live", "kimi_live"], default="whale_live")
    args = parser.parse_args()
    if args.seconds < 1 or args.rounds < 1:
        parser.error("Use at least one second per scenario and one round")
    if args.scenario and (args.compare or args.rounds != 1 or args.skin != "whale_live"):
        parser.error("Endurance runs require a single whale_live scenario")
    with tempfile.TemporaryDirectory() as folder, ExitStack() as stack:
        run(folder, args, stack)

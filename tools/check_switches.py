"""Offscreen render checks for skin changes and gaze extremes."""
from argparse import Namespace
from .reports import new_report
import json
from time import perf_counter, process_time
from PySide6.QtWidgets import QApplication
from ds_km_pet.app import project_root
from ds_km_pet.qt_window import PetWindow
from ds_km_pet.skins import catalog
from ds_km_pet.controller import Expression

if __name__ == "__main__":
    app = QApplication([])
    root = project_root() / "assets"
    skins, errors = catalog(root)
    assert not errors and any(s.id == "kimi_live" and s.interactive for s in skins)
    w = PetWindow(root, skins, Namespace(skin="kimi_live", demo=False, smoke_test=True))
    w.show()
    app.processEvents()
    pos = w.pos()
    results = new_report()
    for i, (pose, gaze, face) in enumerate((
            ((1,0), (-1,0), Expression(-2.5)),
            ((0,1), (1,0), Expression(2.5)),
            ((.6,.8), (0,0), Expression(0,1,"closed")),
            ((0,0), (0,0), Expression(smile=True)))):
        w.pose, w.gaze, w.face = pose, gaze, face
        frame = w.grab().toImage()
        assert frame.save(str(results/f"pose_{i}.png"))
    start, cpu = perf_counter(), process_time()
    for i in range(100):
        skin = skins[i % len(skins)]
        w.change(skin)
        app.processEvents()
        assert w.pos() == pos and w.skin.id == skin.id and bool(w.rig) == skin.interactive
        assert w.pose == (0, 0) and w.gaze == (0, 0)
        assert w.grab().toImage().pixelColor(0,0).alpha() == 0
    stats = dict(switches=100, anchor_drift=0, elapsed_s=round(perf_counter()-start,2),
                 cpu_s=round(process_time()-cpu,2))
    print(stats)
    w.close()
    (results / "switches.json").write_text(json.dumps(stats,indent=2), encoding="utf8")

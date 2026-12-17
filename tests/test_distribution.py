"""Regression contracts for shipped skins. User-installed extras are welcome."""
import csv
from hashlib import sha256
import json
from pathlib import Path, PureWindowsPath
import sys

from ds_km_pet.app import project_root
from ds_km_pet.skins import catalog

ROOT = project_root()


def test_windows_bundle_paths(tmp_path, monkeypatch):
    portable = tmp_path / "桌宠 便携版"
    extracted = tmp_path / "临时 目录"
    (portable / "assets").mkdir(parents=True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(portable / "ds-KM-pet.exe"))
    monkeypatch.setattr(sys, "_MEIPASS", str(extracted), raising=False)
    assert project_root() == portable
    # A self-contained EXE ignores unrelated assets beside the downloaded file.
    (extracted / "assets").mkdir(parents=True)
    assert project_root() == extracted


def test_original_packs_unchanged():
    with (ROOT / "reports/v2/v1-sha256.csv").open(encoding="utf-8-sig", newline="") as f:
        baseline = list(csv.DictReader(f))
    files = {Path(PureWindowsPath(row["File"])): row["Hash"] for row in baseline}
    assert len(files) == 10
    assert {p.parent for p in files} == {
        Path("assets") / name for name in ("whale", "kimi", "gpt", "claude", "zhipu")
    }
    renamed = {"kimi":"blackcat", "zhipu":"bluebird", "gpt":"green", "claude":"fox"}
    for path, digest in files.items():
        if path.parent.name in renamed:
            path = path.parent.with_name(renamed[path.parent.name]) / path.name
        assert sha256((ROOT / path).read_bytes()).hexdigest().upper() == digest, path


def test_distribution_manifest():
    packs = json.loads((ROOT / "packaging/skins.json").read_text("utf8"))
    skins, errors = catalog(ROOT / "assets")
    assert not errors
    actual = {s.id: "interactive" if s.interactive else "static" for s in skins}
    assert packs.get("kimi_live") == "interactive"
    assert {"whale", "blackcat", "green", "fox", "bluebird"} <= packs.keys()
    assert all(packs[name] == "interactive" for name in
               ("claude_live", "gpt_live", "kimi_music_live"))
    assert {name: actual.get(name) for name in packs} == packs

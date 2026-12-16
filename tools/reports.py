"""Keep each local run separate from archived release evidence."""
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def new_report():
    folder = ROOT / "reports" / "runs" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    folder.mkdir(parents=True, exist_ok=False)
    print(f"Report: {folder}", flush=True)
    return folder

"""Run the same offline checks locally, in Windows CI and before packaging."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tomllib

from .reports import ROOT, new_report


def git(*args):
    try:
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True,
                                       stderr=subprocess.DEVNULL, timeout=10).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, help="New directory for a candidate build")
    out = parser.parse_args().report
    if out is None:
        out = new_report()
    else:
        out = out.resolve()
        out.mkdir(parents=True, exist_ok=False)
        print(f"Report: {out}", flush=True)

    env = dict(os.environ, PYTHONUTF8="1", QT_QPA_PLATFORM="offscreen",
               UV_CACHE_DIR=str(ROOT / "build/uv-cache"), UV_PROJECT_ENVIRONMENT=str(ROOT / ".venv"))
    py = [sys.executable, "-m"]
    uv_flags = ["--locked", "--offline", "--default-index", "https://pypi.org/simple"]
    checks = {
        "environment": ["uv", "sync", "--check", *uv_flags],
        "dependencies": ["uv", "pip", "check", "--offline", "--python", sys.executable],
        "requirements": ["uv", "export", *uv_flags, "--no-hashes", "--no-annotate",
                         "--no-emit-project", "--no-header"],
        "assets": [*py, "ds_km_pet", "--check-assets"],
        "tests": [*py, "pytest", "-q", "tests", "--junitxml", str(out / "test-results.xml")],
        "startup": [*py, "ds_km_pet", "--smoke-test"],
        "demo": [*py, "ds_km_pet", "--demo", "--smoke-test"],
    }
    head = git("rev-parse", "--verify", "HEAD")
    status = git("status", "--porcelain") if head else None
    report = {
        "version": tomllib.loads((ROOT / "pyproject.toml").read_text("utf8"))["project"]["version"],
        "python": platform.python_version(), "platform": platform.platform(),
        "commit": head, "dirty": bool(status) if status is not None else None,
        "lock_sha256": hashlib.sha256((ROOT / "uv.lock").read_bytes()).hexdigest(),
        "checks": {}, "passed": False,
    }
    try:
        if Path(sys.prefix).resolve() != (ROOT / ".venv").resolve():
            raise SystemExit("Use .venv/Scripts/python.exe -m tools.verify")
        for name, command in checks.items():
            print(f"== {name} ==", flush=True)
            report["checks"][name] = "failed"
            result = subprocess.run(command, cwd=ROOT, env=env, timeout=180,
                                    capture_output=True, text=True, encoding="utf8", errors="replace")
            (out / f"{name}.log").write_text(result.stdout + result.stderr, encoding="utf8")
            if result.returncode or name != "requirements":
                print(result.stdout + result.stderr, flush=True)
            if result.returncode:
                raise SystemExit(f"{name} failed ({result.returncode})")
            if name == "requirements":
                expected = (ROOT / "requirements-win.txt").read_text("utf8").splitlines()
                if [line for line in expected if not line.startswith("#")] != result.stdout.splitlines():
                    raise SystemExit("requirements-win.txt is stale. Run uv export as shown in its header.")
            report["checks"][name] = "passed"
        report["passed"] = True
    finally:
        (out / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()

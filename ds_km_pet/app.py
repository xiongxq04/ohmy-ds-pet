"""Shared entry point for the source tree and the Windows bundle."""
import argparse
from pathlib import Path
import sys
from .skins import catalog


def embedded_root() -> Path | None:
    # Only one-file builds embed skins. Portable ZIPs keep them beside the EXE.
    bundle = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and bundle and (Path(bundle) / "assets").is_dir():
        return Path(bundle)
    return None


def project_root() -> Path:
    if getattr(sys, "frozen", False):
        bundle = embedded_root()
        if bundle:
            return bundle
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="ds-KM-pet", description="键鼠互动桌宠")
    parser.add_argument("--smoke-test", action="store_true", help="自动验证绘制和退出，不接收后台输入")
    parser.add_argument("--check-assets", action="store_true", help="检查所有角色包")
    parser.add_argument("--backend", choices=["auto", "qt"], default="auto")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--demo", action="store_true", help="合成事件演示，不接收后台输入")
    selection.add_argument("--skin", help="临时选择角色 ID")
    args = parser.parse_args(argv)
    root = project_root() / "assets"
    skins, errors = catalog(root)
    if sys.stderr:
        for key, error in errors.items():
            print(f"{key}: {error}", file=sys.stderr)
    if args.check_assets:
        from .hairpins import BRANDS, artwork
        for brand in BRANDS:
            for side in (0, 1):
                pin = artwork(brand, side)
                if not pin.hasAlphaChannel() or (pin.width(), pin.height()) != (768, 464):
                    return 2
        for skin in skins:
            if sys.stdout:
                print(f"{skin.id}  {skin.title}")
        return 2 if not skins else int(bool(errors))
    try:
        if args.smoke_test and not args.demo and not skins:
            raise RuntimeError("找不到可用皮肤")
        if args.skin and args.skin not in {s.id for s in skins}:
            raise RuntimeError(f"找不到皮肤 {args.skin}")
        from .qt_window import run
        return run(root, skins, args)
    except (ImportError, OSError, RuntimeError, ValueError, SyntaxError) as exc:
        if sys.stderr:
            print(f"ds-KM-pet: {exc}", file=sys.stderr)
        elif not args.smoke_test and sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, str(exc), "ds-KM-pet", 0x10)
        return 2

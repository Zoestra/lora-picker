#!/usr/bin/env python3
"""Regenerate the synthetic sandbox in `dev/` (dummy data only, never live).

    python3 tools/make_sandbox.py            # rebuild images + config + references
    python3 tools/make_sandbox.py --clean    # also wipe dev/data and dev/cache

The sandbox is the only place tests and screenshots run. It is
pinned to port 38120 and uses relative paths, four variants, and two synthetic
reference plates. Nothing here touches your real image library.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from make_demo import build_demo  # noqa: E402

SANDBOX = ROOT / "dev"
PORT = 38120
POSES = 15
VARIANTS = 4
VERSIONS = 4


def write_references(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, label, top in (
        ("ref-front.png", "DEMO REF / FRONT", (30, 40, 70)),
        ("ref-side.png", "DEMO REF / SIDE", (60, 25, 45)),
    ):
        width, height = 480, 720
        image = Image.new("RGB", (width, height), top)
        draw = ImageDraw.Draw(image)
        for y in range(height):
            t = y / height
            draw.line((0, y, width, y), fill=(
                int(top[0] * (1 - t) + 10 * t),
                int(top[1] * (1 - t) + 8 * t),
                int(top[2] * (1 - t) + 14 * t),
            ))
        draw.rectangle((16, 16, width - 16, height - 16), outline=(200, 220, 230), width=2)
        draw.line((16, 60, width - 16, 60), fill=(255, 77, 82), width=2)
        draw.text((28, 26), label, fill=(255, 228, 92))
        draw.ellipse((width / 2 - 60, 120, width / 2 + 60, 240),
                     outline=(217, 247, 247), width=3)
        draw.rectangle((width / 2 - 90, 260, width / 2 + 90, 520),
                       outline=(217, 247, 247), width=3)
        draw.text((28, height - 40), "synthetic sandbox fixture", fill=(150, 170, 170))
        image.save(out / name)


def patch_config() -> None:
    path = SANDBOX / "config.json"
    config = json.loads(path.read_text(encoding="utf-8"))
    config["title"] = "LoRA Picker sandbox (synthetic)"
    config["port"] = PORT
    config["thumbnail_quality"] = 82
    config["sources"] = [{"label": "Synthetic demo renders", "root": "images", "target": "path"}]
    config["data_dir"] = "data"
    config["cache_dir"] = "cache"
    config["mask_export_dir"] = "masks"
    config["fix_flags"] = [
        {"id": "face", "label": "Bad face", "key": "1", "color": "#ff3b30"},
        {"id": "hands", "label": "Bad hands", "key": "2", "color": "#3b82f6"},
        {"id": "skintone", "label": "Skintone", "key": "3", "color": "#f59e0b"},
    ]
    for character in config.get("characters", []):
        if character.get("id") == "character-a":
            character["references"] = [
                {"path": "references/ref-front.png", "label": "Demo front",
                 "variants": ["1", "2"]},
                {"path": "references/ref-side.png", "label": "Demo side",
                 "variants": ["3", "4"]},
            ]
    path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--clean", action="store_true",
                        help="also delete dev/data and dev/cache before rebuilding")
    args = parser.parse_args()

    if args.clean:
        shutil.rmtree(SANDBOX / "data", ignore_errors=True)
        shutil.rmtree(SANDBOX / "cache", ignore_errors=True)

    build_demo(SANDBOX, poses=POSES, variants=VARIANTS, versions=VERSIONS)
    write_references(SANDBOX / "references")
    patch_config()
    (SANDBOX / "data").mkdir(parents=True, exist_ok=True)
    (SANDBOX / "data" / ".gitkeep").touch()
    print(f"sandbox ready: {SANDBOX} on http://127.0.0.1:{PORT}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

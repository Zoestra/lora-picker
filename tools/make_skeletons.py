#!/usr/bin/env python3
"""Write the 15 placeholder skeleton SVGs next to the picker.

Replace these files with the skeletons from the pose pipeline when available;
config.json only needs the relative paths, not this script.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from skeletons import skeleton_svg  # noqa: E402


def main() -> int:
    target = ROOT / "skeletons"
    target.mkdir(exist_ok=True)
    for number in range(1, 16):
        pose_id = f"{number:02d}"
        label = f"Pose {pose_id}"
        (target / f"pose-{pose_id}.svg").write_text(
            skeleton_svg(pose_id, label), encoding="utf-8"
        )
    print(f"wrote 15 skeletons to {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

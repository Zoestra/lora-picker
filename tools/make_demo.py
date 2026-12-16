#!/usr/bin/env python3
"""Generate a synthetic demo library for screenshots / UI work.

Creates `demo/` next to the app; it is not used by the shipped config.
"""
from __future__ import annotations

import argparse
import colorsys
import json
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from skeletons import skeleton_svg  # noqa: E402

POSES = 15
VARIANTS = 3
VERSIONS = 4


def font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


FONT_SMALL = font(18)
FONT_LABEL = font(26, bold=True)
FONT_BIG = font(58, bold=True)


def demo_image(pose: int, variant: int, version: int, character: str,
               size=(480, 720), variants: int = VARIANTS,
               versions: int = VERSIONS) -> Image.Image:
    width, height = size
    seed = pose * 97 + variant * 31 + version * 13 + (1 if character == "character-b" else 0)
    rng = random.Random(seed)
    base_hue = (0.93 + variant * 0.045 + version * 0.012) % 1.0
    if character == "character-b":
        base_hue = (0.52 + variant * 0.05 + version * 0.01) % 1.0
    top = tuple(int(c * 255) for c in colorsys.hls_to_rgb(base_hue, 0.16, 0.55))
    bottom = tuple(int(c * 255) for c in colorsys.hls_to_rgb((base_hue + 0.03) % 1.0, 0.04, 0.5))
    image = Image.new("RGB", size, bottom)
    draw = ImageDraw.Draw(image, "RGBA")
    for y in range(height):
        t = y / height
        colour = tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
        draw.line((0, y, width, y), fill=colour)
    # Faint frame and offset registration marks.
    draw.rectangle((18, 18, width - 18, height - 18), outline=(255, 255, 255, 38), width=2)
    draw.line((18, 54, width - 18, 54), fill=(255, 77, 82, 150), width=1)
    draw.line((18, height - 54, width - 18, height - 54), fill=(93, 243, 254, 90), width=1)
    for corner_x, corner_y, sx, sy in ((18, 18, 1, 1), (width - 18, 18, -1, 1),
                                       (18, height - 18, 1, -1), (width - 18, height - 18, -1, -1)):
        draw.line((corner_x, corner_y, corner_x + 14 * sx, corner_y), fill=(255, 228, 92, 190), width=2)
        draw.line((corner_x, corner_y, corner_x, corner_y + 14 * sy), fill=(255, 228, 92, 190), width=2)

    # A very loose mannequin silhouette, shifted with the pose number.
    cx = width / 2 + rng.uniform(-18, 18)
    lean = rng.uniform(-0.035, 0.035) * height
    head_y = height * 0.23
    shoulder_y = head_y + height * 0.075
    hip_y = height * 0.57
    head_r = width * 0.085
    skin = (
        int(190 + variant * 16 + version * 4),
        int(150 + pose * 2),
        int(170 + version * 8),
        210,
    )
    shadow = (5, 3, 5, 90)
    offset = 14
    for layer, colour in ((offset, shadow), (0, skin)):
        hx = cx + lean * 0.35 + layer
        hy = head_y + layer
        draw.ellipse((hx - head_r, hy - head_r * 1.15, hx + head_r, hy + head_r * 1.15), fill=colour)
        neck = (hx, hy + head_r * 1.05)
        pelvis = (cx + lean - layer, hip_y - layer * 0.4)
        sl = (neck[0] - width * 0.115, shoulder_y + layer * 0.3)
        sr = (neck[0] + width * 0.115, shoulder_y + layer * 0.3)
        draw.polygon([neck, sl, sr, (pelvis[0] + 30, pelvis[1] - 25), (pelvis[0] - 30, pelvis[1] - 25)],
                     fill=colour)
        arm_angle = rng.uniform(0.5, 2.2) + variant * 0.3
        for side in (-1, 1):
            shoulder = sl if side < 0 else sr
            elbow = (shoulder[0] + side * math.cos(arm_angle) * 50,
                     shoulder[1] + math.sin(arm_angle) * 70)
            hand = (elbow[0] + side * math.cos(arm_angle + 0.5) * 44,
                    elbow[1] + math.sin(arm_angle + 0.5) * 55)
            draw.line((shoulder[0], shoulder[1], elbow[0], elbow[1]), fill=colour, width=16)
            draw.line((elbow[0], elbow[1], hand[0], hand[1]), fill=colour, width=13)
        hip_l = (pelvis[0] - 25, pelvis[1])
        hip_r = (pelvis[0] + 25, pelvis[1])
        for side, hip in ((-1, hip_l), (1, hip_r)):
            knee = (hip[0] + side * rng.uniform(8, 34), hip[1] + 105)
            ankle = (knee[0] + side * rng.uniform(-12, 22), knee[1] + 105)
            draw.line((hip[0], hip[1], knee[0], knee[1]), fill=colour, width=20)
            draw.line((knee[0], knee[1], ankle[0], ankle[1]), fill=colour, width=15)

    # Soft glow/vignette, then labels.
    overlay = Image.new("RGBA", size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for radius in range(width, 0, -12):
        alpha = int(110 * (1 - radius / width) ** 2)
        od.ellipse((width / 2 - radius, height * 0.52 - radius * 1.1,
                    width / 2 + radius, height * 0.52 + radius * 1.1),
                   outline=(0, 0, 0, alpha), width=14)
    overlay = overlay.filter(ImageFilter.GaussianBlur(4))
    image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(image, "RGBA")

    draw.text((32, 28), f"POSE {pose:02d}", font=FONT_LABEL, fill=(255, 228, 92, 235))
    draw.text((width - 32, 30), f"{character.upper()}", font=FONT_SMALL, anchor="ra",
              fill=(217, 247, 247, 170))
    draw.text((32, height - 96), f"VARIANT {chr(65 + variant - 1)}  /  v{version}", font=FONT_LABEL,
              fill=(255, 255, 255, 230))
    draw.text((32, height - 58), f"seed {4200 + pose * 111 + variant * 17 + version * 3}  ·  "
                                 f"demo render", font=FONT_SMALL, fill=(200, 215, 215, 150))
    draw.text((width - 32, height - 58), f"{version:02d}/{versions:02d}", font=FONT_SMALL,
              anchor="ra", fill=(255, 255, 255, 120))
    return image


def variant_defs(labels: list[str]) -> list[dict[str, object]]:
    return [
        {"id": str(index), "label": label, "aliases": [chr(96 + index)]}
        for index, label in enumerate(labels, start=1)
    ]


def pad_labels(labels: list[str], count: int) -> list[str]:
    result = list(labels)
    while len(result) < count:
        result.append(f"Variant {len(result) + 1}")
    return result[:count]


def build_demo(target: Path, *, poses: int = POSES, variants: int = VARIANTS,
               versions: int = VERSIONS) -> None:
    images = target / "images"
    data = target / "data"
    images.mkdir(parents=True, exist_ok=True)
    data.mkdir(parents=True, exist_ok=True)
    total = 0
    for character in ("character-a", "character-b"):
        pose_limit = poses if character == "character-a" else min(5, poses)
        char_versions = versions if character == "character-a" else min(2, versions)
        for pose in range(1, pose_limit + 1):
            for variant in range(1, variants + 1):
                for version in range(1, char_versions + 1):
                    image = demo_image(pose, variant, version, character,
                                       variants=variants, versions=versions)
                    name = f"{character}_pose{pose:02d}_v{variant}_{version:04d}.jpg"
                    image.save(images / name, quality=86, optimize=True)
                    total += 1
    labels_a = ["Streetwear", "Formal", "Casual", "Alternate"]
    labels_b = ["Armored", "Unarmored", "Travel", "Alternate"]

    def pose_defs(count: int) -> list[dict[str, object]]:
        return [
            {"id": f"{number:02d}", "label": f"Pose {number:02d}",
             "skeleton": f"../skeletons/pose-{number:02d}.svg"}
            for number in range(1, count + 1)
        ]

    config = {
        "title": "LoRA Picker",
        "host": "127.0.0.1",
        "port": 38110,
        "thumbnail_size": 512,
        "default_character": "character-a",
        "characters": [
            {
                "id": "character-a", "label": "Character A (demo)", "aliases": ["char-a"],
                "variants": variant_defs(pad_labels(labels_a, variants)),
                "poses": pose_defs(poses),
            },
            {
                "id": "character-b", "label": "Character B (demo)", "aliases": ["char-b"],
                "variants": variant_defs(pad_labels(labels_b, variants)),
                "poses": pose_defs(min(5, poses)),
            },
        ],
        "sources": [{"label": "Demo renders", "root": str(images), "target": "path"}],
        "manifest": "manifest.json",
        "data_dir": str(data),
        "cache_dir": str(target / "cache"),
        "max_files": 5000,
    }
    (target / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(f"wrote {total} demo images to {images}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("target", nargs="?", default=str(ROOT / "demo"))
    parser.add_argument("--poses", type=int, default=POSES, help="number of poses per character")
    parser.add_argument("--variants", type=int, default=VARIANTS, help="variants per character")
    parser.add_argument("--versions", type=int, default=VERSIONS, help="versions per pose/variant")
    args = parser.parse_args()
    build_demo(Path(args.target).resolve(), poses=max(1, args.poses),
               variants=max(1, args.variants), versions=max(1, args.versions))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

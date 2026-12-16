"""Generate placeholder OpenPose-ish skeletons for the picker.

The real skeletons are whatever the generation pipeline writes.  These are
deliberately simple, deterministic stick figures used when a pose has no
configured skeleton image yet.
"""
from __future__ import annotations

import hashlib
import html
import math
import random

BONE = "#5df3fe"
JOINT = "#ff5147"
GHOST = "#551c1b"
LABEL = "#a0abab"
GROUND = "#4a1a20"


def _seg(point: tuple[float, float], angle: float, length: float) -> tuple[float, float]:
    rad = math.radians(angle)
    return (point[0] + math.cos(rad) * length, point[1] + math.sin(rad) * length)


def _p(point: tuple[float, float]) -> str:
    return f"{point[0]:.1f},{point[1]:.1f}"


def skeleton_svg(pose_id: str, label: str, width: int = 220, height: int = 300) -> str:
    """Return a self-contained SVG stick figure for *pose_id*."""
    seed = int(hashlib.sha1(f"pose:{pose_id}".encode()).hexdigest()[:12], 16)
    rng = random.Random(seed)
    mode = seed % 5
    lean = rng.uniform(-7, 7)

    cx = width / 2
    neck = (cx + lean, 73)
    pelvis = (cx - lean * 0.4, 163)
    shoulder_l = (neck[0] - 28, neck[1] + 10)
    shoulder_r = (neck[0] + 28, neck[1] + 10)
    hip_l = (pelvis[0] - 15, pelvis[1])
    hip_r = (pelvis[0] + 15, pelvis[1])

    # Arm archetypes: (left upper, left lower offset, right upper, right lower offset)
    if mode == 0:  # relaxed down
        left_a, left_b = rng.uniform(100, 122), rng.uniform(-22, 22)
        right_a, right_b = rng.uniform(58, 80), rng.uniform(-22, 22)
    elif mode == 1:  # wide / open
        left_a, left_b = rng.uniform(125, 158), rng.uniform(-30, 10)
        right_a, right_b = rng.uniform(22, 55), rng.uniform(-10, 30)
    elif mode == 2:  # one arm up
        left_a, left_b = rng.uniform(205, 240), rng.uniform(-35, 25)
        right_a, right_b = rng.uniform(62, 88), rng.uniform(-18, 18)
    elif mode == 3:  # both up
        left_a, left_b = rng.uniform(210, 245), rng.uniform(-30, 30)
        right_a, right_b = rng.uniform(295, 330), rng.uniform(-30, 30)
    else:  # hands near hips
        left_a, left_b = rng.uniform(130, 155), rng.uniform(-75, -35)
        right_a, right_b = rng.uniform(25, 50), rng.uniform(35, 75)

    elbow_l = _seg(shoulder_l, left_a, 46)
    hand_l = _seg(elbow_l, left_a + left_b, 43)
    elbow_r = _seg(shoulder_r, right_a, 46)
    hand_r = _seg(elbow_r, right_a + right_b, 43)

    left_a2 = rng.uniform(78, 102)
    right_a2 = rng.uniform(78, 102)
    if mode == 1:
        left_a2, right_a2 = rng.uniform(68, 82), rng.uniform(98, 112)
    knee_l = _seg(hip_l, left_a2, 56)
    knee_r = _seg(hip_r, right_a2, 56)
    ankle_l = _seg(knee_l, left_a2 + rng.uniform(-8, 8), 55)
    ankle_r = _seg(knee_r, right_a2 + rng.uniform(-8, 8), 55)

    def bone(a: tuple[float, float], b: tuple[float, float]) -> str:
        return f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}"/>'

    bones = [
        bone(neck, shoulder_l),
        bone(neck, shoulder_r),
        bone(shoulder_l, shoulder_r),
        bone(neck, pelvis),
        bone(shoulder_l, elbow_l),
        bone(elbow_l, hand_l),
        bone(shoulder_r, elbow_r),
        bone(elbow_r, hand_r),
        bone(pelvis, hip_l),
        bone(pelvis, hip_r),
        bone(hip_l, hip_r),
        bone(hip_l, knee_l),
        bone(knee_l, ankle_l),
        bone(hip_r, knee_r),
        bone(knee_r, ankle_r),
    ]
    joints = [
        neck,
        shoulder_l,
        shoulder_r,
        elbow_l,
        elbow_r,
        hand_l,
        hand_r,
        pelvis,
        hip_l,
        hip_r,
        knee_l,
        knee_r,
        ankle_l,
        ankle_r,
    ]

    head = (neck[0], neck[1] - 19)
    head_r = 14
    ghost = html.escape(str(pose_id).zfill(2)[-3:])
    safe_label = html.escape(label)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="{safe_label}">',
        '<g fill="none">',
        f'<text x="{width - 10:.1f}" y="54" text-anchor="end" '
        f'font-family="monospace" font-size="62" font-weight="700" '
        f'fill="{GHOST}" opacity="0.85">{ghost}</text>',
        f'<line x1="22" y1="{height - 26}" x2="{width - 22}" y2="{height - 26}" '
        f'stroke="{GROUND}" stroke-width="1.5" stroke-dasharray="3 7"/>',
        f'<g stroke="{BONE}" stroke-width="3" stroke-linecap="round" '
        f'stroke-linejoin="round">',
        *bones,
        "</g>",
        f'<g fill="{JOINT}" stroke="#1a0a0d" stroke-width="1.5">',
    ]
    for joint in joints:
        if joint in (neck, pelvis):
            continue
        parts.append(f'<circle cx="{joint[0]:.1f}" cy="{joint[1]:.1f}" r="4.2"/>')
    parts += [
        "</g>",
        f'<circle cx="{head[0]:.1f}" cy="{head[1]:.1f}" r="{head_r}" '
        f'stroke="{BONE}" stroke-width="3"/>',
        f'<circle cx="{head[0]:.1f}" cy="{head[1]:.1f}" r="3" fill="{JOINT}" stroke="none"/>',
        "</g>",
        f'<text x="{width / 2:.1f}" y="{height - 10}" text-anchor="middle" '
        f'font-family="monospace" font-size="10" letter-spacing="1.5" '
        f'fill="{LABEL}">{safe_label.upper()}</text>',
        "</svg>",
    ]
    return "\n".join(parts)


if __name__ == "__main__":
    print(skeleton_svg("01", "Pose 01"))

#!/usr/bin/env python3
"""End-to-end smoke test for lora-picker (no pytest dependency)."""
from __future__ import annotations

import http.client
import json
import os
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
PORT = 38131
CSRF_TOKEN = ""


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def make_image(path: Path, label: str, color: tuple[int, int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (360, 540), color)
    draw = ImageDraw.Draw(image)
    for y in range(540):
        shade = int(20 + (y / 540) * 50)
        draw.line((0, y, 360, y), fill=(color[0] // 4, color[1] // 4, shade))
    draw.rectangle((24, 24, 336, 516), outline=(240, 240, 240), width=2)
    draw.text((40, 48), label, fill=(255, 255, 255))
    image.save(path, quality=88)


def request(url: str, method: str = "GET", payload: dict | None = None, *,
            headers: dict | None = None, csrf: bool = True,
            content_type: str | None = "application/json"):
    data = None
    final_headers = dict(headers or {})
    if method == "POST":
        data = json.dumps(payload if payload is not None else {}).encode()
        if content_type is not None:
            final_headers.setdefault("Content-Type", content_type)
        if csrf:
            final_headers.setdefault("X-Picker-Token", CSRF_TOKEN)
    elif payload is not None:
        data = json.dumps(payload).encode()
        final_headers.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=final_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, exc.read()


def json_request(url: str, method: str = "GET", payload: dict | None = None, **kwargs):
    status, headers, body = request(url, method, payload, **kwargs)
    return status, headers, json.loads(body)


def raw_http_request(host: str, port: int, method: str, path: str, *,
                     headers: dict | None = None, body: bytes | None = None):
    connection = http.client.HTTPConnection(host, port, timeout=10)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        connection.close()


def raw_socket_request(port: int, payload: bytes) -> bytes:
    with socket.create_connection(("127.0.0.1", port), timeout=10) as connection:
        connection.sendall(payload)
        chunks = []
        while True:
            try:
                chunk = connection.recv(65536)
            except TimeoutError:
                break
            if not chunk:
                break
            chunks.append(chunk)
        return b"".join(chunks)


def wait_healthy(base: str, deadline: float = 25.0) -> dict:
    end = time.time() + deadline
    last = None
    while time.time() < end:
        try:
            status, _, data = json_request(f"{base}/api/health")
            if status == 200:
                return data
        except Exception as exc:  # noqa: BLE001
            last = exc
        time.sleep(0.2)
    raise SystemExit(f"server did not become healthy: {last}")


def main() -> int:
    global CSRF_TOKEN
    port = free_port()
    with tempfile.TemporaryDirectory(prefix="lora-picker-test-") as tmp:
        base_dir = Path(tmp)
        root1 = base_dir / "output-a"
        root2 = base_dir / "output-b"
        extra = base_dir / "manual"
        make_image(base_dir / "refs" / "master.png", "master reference", (70, 70, 90))
        make_image(root1 / "character-a_pose01_v1_0001.png", "p1 v1 old", (90, 20, 40))
        make_image(root1 / "character-a_pose01_v1_0003.png", "p1 v1 new", (140, 30, 50))
        make_image(root1 / "character-a_pose01_v1_0002.png", "p1 v1 mid", (110, 25, 45))
        make_image(root1 / "character-a_pose01_v2_0004.png", "p1 v2", (30, 80, 90))
        make_image(root1 / "character-a_pose02_v2_0005.png", "p2 v2", (40, 120, 80))
        make_image(root2 / "nested" / "character-a_pose02_v3_0006.jpg", "p2 v3", (80, 60, 120))
        make_image(extra / "manual.png", "manifest", (120, 90, 30))
        make_image(base_dir / "outside" / "escape.png", "outside", (5, 5, 5))
        symlink_created = False
        try:
            os.symlink(base_dir / "outside" / "escape.png",
                       root1 / "character-a_pose01_v1_0099.png")
            symlink_created = True
        except OSError:
            pass
        (base_dir / "skeletons").mkdir(parents=True, exist_ok=True)
        (base_dir / "skeletons" / "a-01.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg"><text>A skeleton</text></svg>',
            encoding="utf-8",
        )
        (base_dir / "skeletons" / "b-01.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg"><text>B skeleton</text></svg>',
            encoding="utf-8",
        )

        manifest = {
            "images": [
                {
                    "path": "manual/manual.png",
                    "character": "character-a",
                    "pose": "03",
                    "variant": "1",
                    "version": "9",
                }
            ]
        }
        (base_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

        # Randomise skeleton dir? The app serves its own placeholder skeletons.
        config = {
            "title": "smoke test",
            "host": "127.0.0.1",
            "port": port,
            "thumbnail_size": 256,
            "default_character": "character-a",
            "characters": [
                {
                    "id": "character-a",
                    "label": "Character A",
                    "variants": [
                        {"id": "1", "label": "Variant A", "aliases": ["a"]},
                        {"id": "2", "label": "Variant B"},
                        {"id": "3", "label": "Variant C"},
                    ],
                    "references": [
                        {"path": "refs/master.png", "label": "Master reference",
                         "variants": ["a"]}
                    ],
                    "poses": [
                        {"id": "01", "label": "A Pose 01",
                         "skeleton": "skeletons/a-01.svg"},
                        {"id": "02", "label": "A Pose 02"},
                        {"id": "03", "label": "A Pose 03"},
                    ],
                },
                {
                    "id": "character-b",
                    "label": "Character B",
                    "variants": [{"id": "1", "label": "Variant A"}],
                },
            ],
            "poses": [
                {"id": "01", "label": "Global Pose 01",
                 "skeleton": "skeletons/b-01.svg"},
                {"id": "02", "label": "Global Pose 02"},
                {"id": "03", "label": "Global Pose 03"},
            ],
            "sources": [
                {"label": "A", "root": str(root1), "target": "path"},
                {"label": "B", "root": str(root2), "target": "path"},
            ],
            "manifest": "manifest.json",
            "data_dir": "data",
            "cache_dir": "cache/thumbs",
            "mask_export_dir": "masks",
            "fix_flags": [
                {"id": "hands", "label": "Bad hands", "key": "1", "color": "#ff3b30"},
                {"id": "face", "label": "Bad face", "key": "2", "color": "#3b82f6"},
            ],
        }
        config_path = base_dir / "config.json"
        config_path.write_text(json.dumps(config), encoding="utf-8")

        # Missing config is an error, never a silent fallback to the example.
        missing = subprocess.run(
            [sys.executable, str(ROOT / "app.py"), "--config",
             str(base_dir / "missing.json"), "--scan"],
            capture_output=True, text=True, timeout=10,
        )
        assert missing.returncode != 0
        assert "config not found" in missing.stderr, missing.stderr
        assert "Copy config.example.json" in missing.stderr, missing.stderr

        # The server refuses to expose a local-only board on a non-loopback host.
        remote_config = base_dir / "remote-config.json"
        remote_config.write_text(json.dumps({**config, "host": "0.0.0.0"}), encoding="utf-8")
        refused = subprocess.run(
            [sys.executable, str(ROOT / "app.py"), "--config", str(remote_config),
             "--port", str(free_port())],
            capture_output=True, text=True, timeout=10,
        )
        assert refused.returncode == 2, refused.returncode
        assert "non-loopback" in refused.stderr, refused.stderr

        # Seed an older decisions table (keep/reject/blooper only) so startup has
        # to migrate it to include fix/candidate without losing rows.
        (base_dir / "data").mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(base_dir / "data" / "decisions.db") as con:
            con.execute(
                "CREATE TABLE decisions (id TEXT PRIMARY KEY, path TEXT NOT NULL, "
                "decision TEXT NOT NULL CHECK(decision IN ('keep','reject','blooper')), "
                "updated_at INTEGER NOT NULL)"
            )
            con.execute(
                "INSERT INTO decisions VALUES ('legacy0000000000000', '/tmp/legacy.png', 'reject', 1)"
            )

        process = subprocess.Popen(
            [sys.executable, str(ROOT / "app.py"), "--config", str(config_path), "--port", str(port)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        base = f"http://127.0.0.1:{port}"
        try:
            health = wait_healthy(base)
            CSRF_TOKEN = health["csrf_token"]
            assert health["csrf_header"] == "X-Picker-Token"
            # Host allowlist: foreign names are rejected, loopback names pass.
            status, _, _ = raw_http_request(
                "127.0.0.1", port, "GET", "/api/health",
                headers={"Host": "evil.example"},
            )
            assert status == 403, status
            status, _, _ = raw_http_request(
                "127.0.0.1", port, "GET", "/api/health",
                headers={"Host": f"localhost:{port}"},
            )
            assert status == 200, status

            guard_body = {"id": "deadbeefdeadbeef0000", "decision": "keep"}
            status, _, _ = json_request(
                f"{base}/api/decision", "POST", guard_body,
                headers={"Origin": "http://evil.example"},
            )
            assert status == 403, status
            status, _, _ = json_request(
                f"{base}/api/decision", "POST", guard_body, csrf=False,
            )
            assert status == 403, status
            status, _, _ = json_request(
                f"{base}/api/decision", "POST", guard_body,
                csrf=False, headers={"X-Picker-Token": "wrong"},
            )
            assert status == 403, status
            status, _, _ = json_request(
                f"{base}/api/decision", "POST", guard_body, content_type="text/plain",
            )
            assert status == 415, status
            # A same-origin POST reaches the route but fails on the unknown ID.
            status, _, _ = json_request(
                f"{base}/api/decision", "POST", guard_body,
                headers={"Origin": base},
            )
            assert status == 404, status

            post_head = (
                f"POST /api/refresh HTTP/1.1\r\n"
                f"Host: 127.0.0.1:{port}\r\n"
                f"Origin: http://127.0.0.1:{port}\r\n"
                f"Content-Type: application/json\r\n"
                f"X-Picker-Token: {CSRF_TOKEN}\r\n"
                f"Connection: close\r\n"
            )
            for length, status_line in (("-1", b"400"), ("nope", b"400"), ("8388609", b"413")):
                response = raw_socket_request(
                    port, (post_head + f"Content-Length: {length}\r\n\r\n").encode(),
                )
                assert response.startswith(b"HTTP/1.1 " + status_line + b" "), response[:80]

            with sqlite3.connect(base_dir / "data" / "decisions.db") as con:
                legacy = con.execute(
                    "SELECT decision FROM decisions WHERE id='legacy0000000000000'"
                ).fetchone()
            assert legacy == ("reject",), legacy
            deadline = time.time() + 20
            snapshot = None
            while time.time() < deadline:
                _, _, snapshot = json_request(f"{base}/api/library?character=character-a")
                if not snapshot["scanning"] and snapshot["totals"]["images"]:
                    break
                time.sleep(0.2)
            assert snapshot is not None, "no snapshot"
            assert snapshot["totals"]["images"] == 7, snapshot["totals"]
            if symlink_created:
                leaked = [item for item in snapshot.get("unmatched", [])
                          if item.get("file") == "character-a_pose01_v1_0099.png"]
                assert leaked and leaked[0]["reason"] == "symlink points outside source root", leaked
            assert len(snapshot["references"]) == 1, snapshot["references"]
            reference = snapshot["references"][0]
            assert reference["variants"] == ["1"], reference
            status, ref_headers, ref_body = request(f"{base}{reference['url']}")
            assert status == 200 and len(ref_body) > 100
            assert ref_headers.get_content_type() == "image/png"
            pose01 = next(pose for pose in snapshot["poses"] if pose["key"] == "1")
            assert pose01["label"] == "A Pose 01", pose01
            assert "character=character-a" in pose01["skeleton"], pose01["skeleton"]
            # A character without its own poses falls back to top-level poses.
            _, _, snapshot_b = json_request(f"{base}/api/library?character=character-b")
            pose_b_01 = next(pose for pose in snapshot_b["poses"] if pose["key"] == "1")
            assert pose_b_01["label"] == "Global Pose 01", pose_b_01
            assert "character=character-b" in pose_b_01["skeleton"], pose_b_01["skeleton"]
            # The same pose id resolves to different skeleton files per character.
            status, _, skeleton_a = request(f"{base}{pose01['skeleton']}")
            assert status == 200 and b"A skeleton" in skeleton_a
            status, _, skeleton_b = request(f"{base}{pose_b_01['skeleton']}")
            assert status == 200 and b"B skeleton" in skeleton_b
            variant1 = next(variant for variant in pose01["variants"] if variant["key"] == "1")
            labels = [attempt["version_label"] for attempt in variant1["attempts"]]
            assert labels == ["v1", "v2", "v3"], labels
            attempt = variant1["attempts"][1]
            assert attempt["decision"] is None

            status, headers, thumb = request(f"{base}{attempt['thumb']}")
            assert status == 200, status
            assert headers.get_content_type() == "image/webp", headers.get_content_type()
            assert len(thumb) > 100

            status, _, skeleton = request(f"{base}/api/skeleton/1")
            assert status == 200 and b"<svg" in skeleton

            status, _, result = json_request(
                f"{base}/api/decision", "POST", {"id": attempt["id"], "decision": "keep"}
            )
            assert status == 200 and result["decision"] == "keep", result

            _, _, snapshot = json_request(f"{base}/api/library?character=character-a")
            assert snapshot["totals"]["kept"] == 1, snapshot["totals"]
            ordered = snapshot["poses"][0]["variants"][0]["attempts"]
            updated = next(a for a in ordered if a["id"] == attempt["id"])
            assert updated["decision"] == "keep"
            assert ordered[0]["id"] == attempt["id"], [a["id"] for a in ordered]
            assert ordered[0]["latest"] is False

            blooper_attempt = variant1["attempts"][2]
            status, _, result = json_request(
                f"{base}/api/decision", "POST",
                {"id": blooper_attempt["id"], "decision": "blooper"},
            )
            assert status == 200 and result["decision"] == "blooper", result
            _, _, snapshot = json_request(f"{base}/api/library?character=character-a")
            assert snapshot["totals"]["kept"] == 1, snapshot["totals"]
            assert snapshot["totals"]["bloopers"] == 1, snapshot["totals"]
            ordered = snapshot["poses"][0]["variants"][0]["attempts"]
            assert [a["decision"] for a in ordered[:2]] == ["keep", "blooper"], [a["decision"] for a in ordered]

            # Fix and Candidate are first-class decisions; Fix categories come
            # from painted mask layers, not from separate image tags.
            fix_attempt = variant1["attempts"][0]
            _, _, before_fix = json_request(f"{base}/api/library?character=character-a")
            undecided_before = before_fix["totals"]["undecided"]
            status, _, result = json_request(
                f"{base}/api/decision", "POST",
                {"id": fix_attempt["id"], "decision": "fix"},
            )
            assert status == 200 and result["decision"] == "fix", result
            _, _, snapshot = json_request(f"{base}/api/library?character=character-a")
            assert snapshot["totals"]["fixes"] == 1, snapshot["totals"]
            # Marking a shot Fix removes it from the undecided queue at once,
            # before any mask is painted.
            assert snapshot["totals"]["undecided"] == undecided_before - 1, snapshot["totals"]

            # Mask strokes are stored and exported as per-flag masks plus a
            # ComfyUI-style alpha-masked copy.
            strokes = [
                {"flag": "hands", "erase": False, "size": 24,
                 "points": [[100, 100], [200, 100]]},
                {"flag": "face", "erase": False, "size": 20,
                 "points": [[150, 100], [250, 200]]},
            ]
            status, _, result = json_request(
                f"{base}/api/mask", "POST",
                {"id": fix_attempt["id"], "strokes": strokes},
            )
            assert status == 200 and result["masked"] is True, result
            mask_dir = base_dir / "masks" / "character-a"
            stem = Path(fix_attempt["name"]).stem
            expected = {
                f"{stem}__mask_hands.png",
                f"{stem}__mask_face.png",
                f"{stem}__mask.png",
                f"{stem}__mask_color.png",
                f"{stem}__masked.png",
            }
            names = {path.name for path in mask_dir.glob("*")}
            assert expected <= names, names
            hands_mask = Image.open(mask_dir / f"{stem}__mask_hands.png")
            assert hands_mask.mode == "L" and hands_mask.size == (360, 540), hands_mask.size
            assert hands_mask.getpixel((150, 100)) == 255
            assert hands_mask.getpixel((10, 10)) == 0
            face_mask = Image.open(mask_dir / f"{stem}__mask_face.png")
            # The face layer overlaps the hands layer; both retain their pixels.
            assert face_mask.getpixel((250, 200)) == 255
            assert face_mask.getpixel((150, 100)) == 255
            assert hands_mask.getpixel((150, 100)) == 255
            color_mask = Image.open(mask_dir / f"{stem}__mask_color.png").convert("RGB")
            # Additive preview: overlapping red + blue blends rather than replaces.
            assert color_mask.getpixel((150, 100)) == (255, 189, 255)
            assert color_mask.getpixel((250, 200)) == (59, 130, 246)
            masked_image = Image.open(mask_dir / f"{stem}__masked.png")
            assert masked_image.mode == "RGBA"
            assert masked_image.getpixel((150, 100))[3] == 0
            assert masked_image.getpixel((10, 10))[3] == 255
            status, _, reloaded = json_request(f"{base}/api/mask/{fix_attempt['id']}")
            assert status == 200 and len(reloaded["strokes"]) == 2, reloaded
            _, _, snapshot = json_request(f"{base}/api/library?character=character-a")
            fixed = next(a for p in snapshot["poses"] for v in p["variants"]
                         for a in v["attempts"] if a["id"] == fix_attempt["id"])
            assert fixed["masked"] is True, fixed
            assert fixed["mask_categories"] == ["hands", "face"], fixed
            # Painting layers changes its categories, not its undecided state.
            assert snapshot["totals"]["undecided"] == undecided_before - 1, snapshot["totals"]

            # Unknown mask categories are rejected.
            status, _, _ = json_request(
                f"{base}/api/mask", "POST",
                {"id": fix_attempt["id"], "strokes": [
                    {"flag": "nope", "erase": False, "size": 10, "points": [[1, 1]]},
                ]},
            )
            assert status == 400, status

            # An eraser stroke clears only the mask it belongs to.
            status, _, result = json_request(
                f"{base}/api/mask", "POST",
                {"id": fix_attempt["id"], "strokes": strokes + [
                    {"flag": "hands", "erase": True, "size": 80,
                     "points": [[150, 100]]},
                ]},
            )
            assert status == 200 and result["masked"] is True, result
            hands_mask = Image.open(mask_dir / f"{stem}__mask_hands.png")
            assert hands_mask.getpixel((150, 100)) == 0
            face_mask = Image.open(mask_dir / f"{stem}__mask_face.png")
            assert face_mask.getpixel((250, 200)) == 255
            assert face_mask.getpixel((150, 100)) == 255

            # Fully erasing one layer drops only that category; other layers
            # and their files survive.
            status, _, result = json_request(
                f"{base}/api/mask", "POST",
                {"id": fix_attempt["id"], "strokes": [
                    {"flag": "hands", "erase": True, "size": 300,
                     "points": [[150, 100]]},
                    {"flag": "face", "erase": False, "size": 20,
                     "points": [[250, 200]]},
                ]},
            )
            assert status == 200 and result["mask_categories"] == ["face"], result
            assert not (mask_dir / f"{stem}__mask_hands.png").exists()
            assert (mask_dir / f"{stem}__mask_face.png").exists()
            _, _, snapshot = json_request(f"{base}/api/library?character=character-a")
            fixed = next(a for p in snapshot["poses"] for v in p["variants"]
                         for a in v["attempts"] if a["id"] == fix_attempt["id"])
            assert fixed["mask_categories"] == ["face"], fixed
            # Restore both layers before checking the export payload.
            status, _, result = json_request(
                f"{base}/api/mask", "POST",
                {"id": fix_attempt["id"], "strokes": strokes},
            )
            assert status == 200 and result["mask_categories"] == ["hands", "face"], result

            candidate_attempt = next(
                a for p in snapshot["poses"] for v in p["variants"] for a in v["attempts"]
                if a["decision"] is None
            )
            status, _, result = json_request(
                f"{base}/api/decision", "POST",
                {"id": candidate_attempt["id"], "decision": "candidate"},
            )
            assert status == 200 and result["decision"] == "candidate", result
            _, _, snapshot = json_request(f"{base}/api/library?character=character-a")
            assert snapshot["totals"]["candidates"] == 1, snapshot["totals"]
            assert snapshot["totals"]["undecided"] == undecided_before - 2, snapshot["totals"]

            status, huge, exported = request(f"{base}/api/export?character=character-a")
            payload = json.loads(exported)
            assert status == 200 and payload["count"] == 1, payload
            assert payload["groups"][0]["images"][0]["path"].endswith("character-a_pose01_v1_0002.png")
            assert payload["fix_count"] == 1, payload
            assert payload["fix"][0]["mask_categories"] == ["hands", "face"], payload["fix"]

            # Empty strokes remove the exports and the masked marker.
            status, _, result = json_request(
                f"{base}/api/mask", "POST",
                {"id": fix_attempt["id"], "strokes": []},
            )
            assert status == 200 and result["masked"] is False, result
            assert not list(mask_dir.glob("*")), list(mask_dir.glob("*"))

            _, _, snapshot = json_request(f"{base}/api/library?character=character-a")
            assert snapshot["totals"]["undecided"] == undecided_before - 2, snapshot["totals"]

            status, _, _ = json_request(f"{base}/api/decision", "POST", {"id": "deadbeefdeadbeef0000", "decision": "keep"})
            assert status == 404, status

            status, _, body = request(f"{base}/static/app.js")
            assert status == 200 and b"openLightbox" in body

            # Move an accepted shot to another pose/variant, then restore it.
            status, _, moved = json_request(
                f"{base}/api/move", "POST",
                {"id": attempt["id"], "pose": "02", "variant": "2"},
            )
            assert status == 200 and moved["reassigned"] is True, moved
            _, _, snapshot = json_request(f"{base}/api/library?character=character-a")
            target_pose = next(p for p in snapshot["poses"] if p["key"] == "2")
            target_variant = next(v for v in target_pose["variants"] if v["key"] == "2")
            target_ids = [a["id"] for a in target_variant["attempts"]]
            assert attempt["id"] in target_ids, target_ids
            moved_attempt = next(a for a in target_variant["attempts"] if a["id"] == attempt["id"])
            assert moved_attempt["reassigned"] is True
            assert moved_attempt["decision"] == "keep"
            # The override is applied after a rescan too.
            json_request(f"{base}/api/refresh", "POST", {})
            deadline = time.time() + 15
            while time.time() < deadline:
                _, _, refreshed = json_request(f"{base}/api/library?character=character-a")
                if not refreshed["scanning"]:
                    break
                time.sleep(0.2)
            target_pose = next(p for p in refreshed["poses"] if p["key"] == "2")
            target_variant = next(v for v in target_pose["variants"] if v["key"] == "2")
            assert attempt["id"] in [a["id"] for a in target_variant["attempts"]]
            status, _, restored = json_request(
                f"{base}/api/move", "POST", {"id": attempt["id"], "clear": True}
            )
            assert status == 200 and restored["reassigned"] is False, restored
            _, _, snapshot = json_request(f"{base}/api/library?character=character-a")
            source_pose = next(p for p in snapshot["poses"] if p["key"] == "1")
            source_variant = next(v for v in source_pose["variants"] if v["key"] == "1")
            assert attempt["id"] in [a["id"] for a in source_variant["attempts"]]

            status, _, result = json_request(f"{base}/api/refresh", "POST", {})
            assert status == 200 and result["ok"] is True

            # Editing config.json and refreshing reloads the config in place.
            time.sleep(0.02)
            config["characters"][0]["poses"].append({"id": "04", "label": "A Pose 04"})
            config_path.write_text(json.dumps(config), encoding="utf-8")
            status, _, result = json_request(f"{base}/api/refresh", "POST", {})
            assert status == 200 and result["ok"] is True, result
            deadline = time.time() + 15
            while time.time() < deadline:
                _, _, snapshot = json_request(f"{base}/api/library?character=character-a")
                if not snapshot["scanning"] and any(p["key"] == "4" for p in snapshot["poses"]):
                    break
                time.sleep(0.2)
            assert any(p["key"] == "4" for p in snapshot["poses"]), [p["key"] for p in snapshot["poses"]]
            assert snapshot["totals"]["kept"] == 1, snapshot["totals"]
            print("smoke test: OK (7 images, 3 roots, sorting, thumb, decisions, blooper, fix masks, move, export, config reload)")
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
            stderr = process.stderr.read() if process.stderr else ""
            if process.returncode not in (0, -15, 143):
                print(stderr, file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

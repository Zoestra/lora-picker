#!/usr/bin/env python3
"""LoRA Picker — a local, read-only preview board for LoRA prep.

The server binds to 127.0.0.1 by default. Images can live in any number of
folders; the scanner is configured entirely in config.json (and an optional
manifest).

Run:
    python3 app.py                 # serve in the browser
    python3 desktop.py             # open the desktop window
    python3 app.py --scan          # print what would be shown, then exit
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import ipaddress
import json
import math
import mimetypes
import os
import re
import secrets
import signal
import sqlite3
import sys
import threading
import time
import traceback
from dataclasses import dataclass, field
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlsplit

from skeletons import skeleton_svg

APP_NAME = "lora-picker"
APP_VERSION = "0.7.0"
BASE_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG = BASE_DIR / "config.json"
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"}
DEFAULT_PATTERN = (
    r"(?ix)"
    r"(?:(?P<character>[^/\\]+?)[ /_-]+)?"
    r"pose[ _-]?(?P<pose>\d{1,3})"
    r"(?:[ _-]+v(?:ar(?:iant)?)?[ _-]?(?P<variant>[a-z0-9]+))?"
    r"(?:[ _-]+(?P<version>\d+))?"
    r"[^/\\]*\.(?:png|jpe?g|webp|gif|bmp|tiff?)$"
)
DEFAULT_EXCLUDES = {
    ".git",
    ".hg",
    ".svn",
    ".tox",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
}
DECISION_VALUES = ("keep", "reject", "blooper", "fix", "candidate")
DECISION_SET = set(DECISION_VALUES)
# Keys the picker already owns. A mask-category shortcut must not shadow one.
RESERVED_FLAG_KEYS = {
    "a", "b", "r", "f", "c", "x", "e", "0", "+", "-", "=", "?", "[", "]",
    "escape", "enter", " ", "arrowleft", "arrowright", "arrowup", "arrowdown",
}
# Default colors for fix problems, in config order. Each flag may override
# with its own "color" (#rrggbb).
FIX_FLAG_COLORS = (
    "#ff3b30", "#3b82f6", "#22c55e", "#e879f9", "#06b6d4",
    "#f59e0b", "#a855f7", "#eab308", "#14b8a6", "#f472b6",
)
MAX_MASK_POINTS = 200000
MAX_MASK_STROKES = 5000
MAX_MASK_STROKE_SIZE = 2000
MAX_UNMATCHED_SAMPLES = 12
MAX_MANIFEST_WARNINGS = 12
MAX_POST_BYTES = 8 * 1024 * 1024
REQUEST_TIMEOUT_SECONDS = 15
CSRF_HEADER = "X-Picker-Token"


def norm_hex_color(value: Any) -> str:
    text = str(value or "").strip()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", text):
        return text.lower()
    if re.fullmatch(r"#[0-9a-fA-F]{3}", text):
        return "#" + "".join(ch * 2 for ch in text[1:].lower())
    return ""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def norm_key(value: Any) -> str:
    """Canonical key for character/pose/variant comparison."""
    text = str(value if value is not None else "").strip().lower()
    text = re.sub(r"\s+", "-", text)
    if re.fullmatch(r"\d+", text):
        return str(int(text))
    return text


def norm_char(value: Any) -> str:
    text = str(value if value is not None else "").strip().lower()
    return re.sub(r"[\s_]+", "-", text).strip("-")


def pretty(value: Any) -> str:
    text = str(value if value is not None else "").strip()
    text = re.sub(r"[-_]+", " ", text)
    return text[:1].upper() + text[1:] if text else "Unnamed"


def natural_key(value: Any) -> list[Any]:
    return [int(part) if part.isdigit() else part.lower()
            for part in re.split(r"(\d+)", str(value))]


def expand_path(value: Any, base: Path) -> Path:
    text = os.path.expandvars(os.path.expanduser(str(value)))
    path = Path(text)
    if not path.is_absolute():
        path = base / path
    return path.resolve()


def is_loopback_host(value: Any) -> bool:
    text = str(value or "").strip().strip("[]").lower()
    if text == "localhost":
        return True
    try:
        return ipaddress.ip_address(text).is_loopback
    except ValueError:
        return False


def version_number(raw: Any) -> int | None:
    if raw is None or str(raw).strip() == "":
        return None
    match = re.search(r"\d+", str(raw))
    return int(match.group(0)) if match else None


def version_label(raw: Any, index: int) -> str:
    if raw is None or str(raw).strip() == "":
        return f"#{index}"
    text = str(raw).strip()
    number = version_number(text)
    if number is not None:
        return f"v{number}"
    return text


def image_is_undecided(image: dict[str, Any]) -> bool:
    """Undecided means no decision yet; a Fix mark leaves the queue at once."""
    return not image.get("decision")


@dataclass
class Config:
    path: Path
    base: Path
    raw: dict[str, Any]
    title: str
    host: str
    port: int
    thumbnail_size: int
    thumbnail_quality: int
    max_files: int
    data_dir: Path
    cache_dir: Path
    manifest_path: Path
    characters: list[dict[str, Any]]
    variants: list[dict[str, Any]]
    poses: list[dict[str, Any]]
    sources: list[dict[str, Any]]
    references: list[dict[str, Any]]
    fix_flags: list[dict[str, Any]]
    mask_export_dir: Path
    default_character: str | None
    skip_hidden: bool
    exclude_dirs: set[str]

    def character(self, char_id: str) -> dict[str, Any] | None:
        for item in self.characters:
            if item["id"] == char_id:
                return item
        return None


def _norm_variant(item: Any) -> dict[str, Any] | None:
    if isinstance(item, str):
        if not item.strip():
            return None
        return {"id": item.strip(), "key": norm_key(item), "label": pretty(item), "aliases": []}
    if not isinstance(item, dict):
        return None
    variant_id = item.get("id", item.get("variant", item.get("name")))
    if variant_id is None or str(variant_id).strip() == "":
        return None
    aliases = item.get("aliases") or []
    if isinstance(aliases, str):
        aliases = [aliases]
    return {
        "id": str(variant_id).strip(),
        "key": norm_key(variant_id),
        "label": str(item.get("label") or pretty(variant_id)),
        "aliases": [str(a) for a in aliases],
    }


def _norm_reference(item: Any) -> dict[str, Any] | None:
    if isinstance(item, str):
        item = {"path": item}
    if not isinstance(item, dict):
        return None
    path = item.get("path", item.get("file", item.get("image")))
    if path is None or str(path).strip() == "":
        return None
    label = item.get("label")
    raw_variants = item.get(
        "variant", item.get("variants", item.get("bind",
                          item.get("for_variant", item.get("for_variants"))))
    )
    if isinstance(raw_variants, (str, int)):
        variants = [str(raw_variants).strip()] if str(raw_variants).strip() else []
    elif isinstance(raw_variants, list):
        variants = [str(value).strip() for value in raw_variants if str(value).strip()]
    else:
        variants = []
    return {
        "path": str(path).strip(),
        "label": str(label) if label else Path(str(path)).stem,
        "variants": variants,
    }


def _norm_fix_flag(item: Any) -> dict[str, Any] | None:
    if isinstance(item, str):
        item = {"id": item}
    if not isinstance(item, dict):
        return None
    flag_id = item.get("id", item.get("flag", item.get("name")))
    if flag_id is None or str(flag_id).strip() == "":
        return None
    key = item.get("key", item.get("shortcut", item.get("bind", "")))
    aliases = item.get("aliases") or []
    if isinstance(aliases, str):
        aliases = [aliases]
    return {
        "id": str(flag_id).strip(),
        "label": str(item.get("label") or pretty(flag_id)),
        "key": str(key or "").strip().lower(),
        "color": str(item.get("color") or "").strip(),
        "aliases": [str(a).strip().lower() for a in aliases if str(a).strip()],
    }


def _refs_from(value: Any) -> list[dict[str, Any]]:
    if value is None:
        return []
    items = value if isinstance(value, list) else [value]
    result = []
    for item in items:
        normed = _norm_reference(item)
        if normed:
            result.append(normed)
    return result


def _norm_character(item: Any) -> dict[str, Any] | None:
    if isinstance(item, str):
        item = {"id": item}
    if not isinstance(item, dict):
        return None
    char_id = item.get("id", item.get("character", item.get("name")))
    if char_id is None or str(char_id).strip() == "":
        return None
    aliases = item.get("aliases") or []
    if isinstance(aliases, str):
        aliases = [aliases]
    variants = []
    for variant in item.get("variants") or []:
        normed = _norm_variant(variant)
        if normed:
            variants.append(normed)
    raw_poses = item.get("poses") or []
    if isinstance(raw_poses, dict):
        raw_poses = [raw_poses]
    poses = []
    for pose in raw_poses:
        normed = _norm_pose(pose)
        if normed:
            poses.append(normed)
    references = _refs_from(
        item.get("references") or item.get("reference")
        or item.get("master_reference") or item.get("refs")
    )
    return {
        "id": str(char_id).strip(),
        "key": norm_char(char_id),
        "label": str(item.get("label") or pretty(char_id)),
        "aliases": [str(a) for a in aliases],
        "variants": variants,
        "poses": poses,
        "references": references,
    }


def _norm_pose(item: Any) -> dict[str, Any] | None:
    if isinstance(item, str):
        item = {"id": item}
    if not isinstance(item, dict):
        return None
    pose_id = item.get("id", item.get("pose", item.get("name")))
    if pose_id is None or str(pose_id).strip() == "":
        return None
    aliases = item.get("aliases") or []
    if isinstance(aliases, str):
        aliases = [aliases]
    label = str(item.get("label") or (f"Pose {int(pose_id):02d}"
                                       if str(pose_id).isdigit() else pretty(pose_id)))
    return {
        "id": str(pose_id).strip(),
        "key": norm_key(pose_id),
        "label": label,
        "skeleton": item.get("skeleton"),
        "aliases": [str(a) for a in aliases],
    }


def load_config(path_value: str | Path) -> Config:
    # config.example.json is reference material only; never fall back to it.
    actual = Path(path_value).expanduser()
    if not actual.exists():
        raise SystemExit(
            f"lora-picker: config not found: {actual}\n"
            "Copy config.example.json to config.json and edit it."
        )

    try:
        raw = json.loads(actual.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"lora-picker: cannot read {actual}: {exc}") from exc
    if not isinstance(raw, dict):
        raise SystemExit(f"lora-picker: {actual} must contain a JSON object")

    base = actual.parent.resolve()
    characters = [c for c in (_norm_character(x) for x in raw.get("characters") or []) if c]
    variants = [v for v in (_norm_variant(x) for x in raw.get("variants") or []) if v]
    poses = [p for p in (_norm_pose(x) for x in raw.get("poses") or []) if p]
    sources = [s for s in (raw.get("sources") or []) if isinstance(s, dict)]
    references = _refs_from(
        raw.get("references") or raw.get("reference")
        or raw.get("master_reference") or raw.get("refs")
    )
    fix_flags = [f for f in (_norm_fix_flag(x) for x in raw.get("fix_flags") or []) if f]

    default_character = raw.get("default_character")
    if default_character is not None:
        default_character = str(default_character).strip() or None

    try:
        port = int(raw.get("port", 38110))
    except (TypeError, ValueError):
        raise SystemExit("lora-picker: config 'port' must be an integer") from None

    exclude = set(DEFAULT_EXCLUDES)
    for item in raw.get("exclude_dirs") or []:
        exclude.add(str(item))

    return Config(
        path=actual.resolve(),
        base=base,
        raw=raw,
        title=str(raw.get("title") or "LoRA Picker"),
        host=str(raw.get("host") or "127.0.0.1"),
        port=port,
        thumbnail_size=max(96, int(raw.get("thumbnail_size", 512))),
        thumbnail_quality=min(95, max(30, int(raw.get("thumbnail_quality", 82)))),
        max_files=max(1, int(raw.get("max_files", 20000))),
        data_dir=expand_path(raw.get("data_dir", "data"), base),
        cache_dir=expand_path(raw.get("cache_dir", "cache/thumbs"), base),
        manifest_path=expand_path(raw.get("manifest", "manifest.json"), base),
        characters=characters,
        variants=variants,
        poses=poses,
        sources=sources,
        references=references,
        fix_flags=fix_flags,
        mask_export_dir=expand_path(raw.get("mask_export_dir", "masks"), base),
        default_character=default_character,
        skip_hidden=bool(raw.get("skip_hidden", True)),
        exclude_dirs=exclude,
    )


@dataclass
class ScanResult:
    images: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    sources: list[dict[str, Any]] = field(default_factory=list)
    unmatched: list[dict[str, str]] = field(default_factory=list)
    unmatched_count: int = 0


class Scanner:
    def __init__(self, config: Config):
        self.config = config
        self.images: list[dict[str, Any]] = []
        self.warnings: list[str] = []
        self.sources: list[dict[str, Any]] = []
        self.unmatched: list[dict[str, str]] = []
        self.unmatched_count = 0
        self._seen: set[str] = set()

    # -- helpers ---------------------------------------------------------
    def _warn(self, message: str) -> None:
        if message not in self.warnings:
            self.warnings.append(message)

    def _unmatched(self, root: Path | None, filename: str, reason: str) -> None:
        self.unmatched_count += 1
        if len(self.unmatched) < MAX_UNMATCHED_SAMPLES:
            self.unmatched.append({
                "root": str(root) if root else "manifest",
                "file": filename,
                "reason": reason,
            })

    def _add(
        self,
        path: Path,
        *,
        character: Any,
        pose: Any,
        variant: Any,
        version: Any,
        source: str,
        base: Path,
    ) -> bool:
        if not str(pose or "").strip():
            self._unmatched(base, path.name, "no pose in filename or config")
            return False
        if not str(variant or "").strip():
            self._unmatched(base, path.name, "no variant in filename or config")
            return False
        try:
            if not path.is_file():
                return False
            stat = path.stat()
        except OSError:
            return False
        if path.suffix.lower() not in IMAGE_EXTS:
            return False
        real = path.resolve()
        key = str(real)
        if key in self._seen:
            return False
        self._seen.add(key)
        image_id = hashlib.sha1(key.encode("utf-8")).hexdigest()[:20]
        char_value = str(character or self.config.default_character or "default").strip()
        self.images.append({
            "id": image_id,
            "path": key,
            "name": path.name,
            "character": char_value,
            "pose": str(pose).strip(),
            "variant": str(variant).strip(),
            "version": None if version is None or str(version).strip() == "" else str(version).strip(),
            "version_num": version_number(version),
            "mtime": stat.st_mtime,
            "mtime_ns": stat.st_mtime_ns,
            "mtime_iso": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(timespec="seconds"),
            "size": stat.st_size,
            "source": source,
        })
        return True

    # -- manifest --------------------------------------------------------
    def _read_manifest(self) -> None:
        manifest = self.config.manifest_path
        if not manifest.is_file():
            return
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            self._warn(f"manifest {manifest}: {exc}")
            return
        entries = data.get("images") if isinstance(data, dict) else data
        if not isinstance(entries, list):
            self._warn(f"manifest {manifest}: expected an 'images' list")
            return
        for entry in entries:
            if isinstance(entry, str):
                self._unmatched(manifest, entry, "manifest entry must be an object with pose/variant")
                continue
            if not isinstance(entry, dict) or not entry.get("path"):
                self._unmatched(manifest, json.dumps(entry)[:120], "manifest entry has no path")
                continue
            path = expand_path(entry["path"], manifest.parent)
            try:
                added = self._add(
                    path,
                    character=entry.get("character"),
                    pose=entry.get("pose"),
                    variant=entry.get("variant"),
                    version=entry.get("version", entry.get("attempt")),
                    source="manifest",
                    base=manifest.parent,
                )
                if not added and not path.is_file():
                    self._warn(f"manifest entry is missing: {path}")
            except Exception as exc:  # noqa: BLE001 - keep scanning the rest
                self._warn(f"manifest entry {entry.get('path')!r}: {exc}")

    # -- source folders --------------------------------------------------
    def _scan_source(self, source: dict[str, Any], index: int) -> None:
        label = str(source.get("label") or source.get("name") or f"source {index + 1}")
        root_raw = source.get("root") or source.get("path")
        status: dict[str, Any] = {
            "label": label,
            "root": str(root_raw or ""),
            "exists": False,
            "matched": 0,
            "unmatched": 0,
            "error": None,
        }
        self.sources.append(status)
        if not root_raw:
            status["error"] = "no root configured"
            self._warn(f"{label}: no root configured")
            return
        root = expand_path(root_raw, self.config.base)
        status["root"] = str(root)
        if not root.is_dir():
            status["error"] = "folder does not exist"
            self._warn(f"{label}: folder does not exist: {root}")
            return
        status["exists"] = True

        pattern_text = source.get("pattern") or DEFAULT_PATTERN
        try:
            pattern = re.compile(pattern_text, re.IGNORECASE)
        except re.error as exc:
            status["error"] = f"bad regex: {exc}"
            self._warn(f"{label}: bad regex: {exc}")
            return

        target = str(source.get("target") or "path").lower()
        source_character = source.get("character")
        source_pose = source.get("pose")
        source_variant = source.get("variant")
        source_version = source.get("version")
        exclude = [str(x) for x in source.get("exclude") or []]
        extensions = {str(x).lower() for x in source.get("extensions") or []} or IMAGE_EXTS

        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            if self.config.skip_hidden:
                dirnames[:] = [d for d in dirnames if not d.startswith(".")]
            dirnames[:] = [
                d for d in dirnames
                if d not in self.config.exclude_dirs
                and not any(fnmatch.fnmatch(str((Path(dirpath) / d).relative_to(root)), pat)
                            for pat in exclude)
            ]
            for filename in filenames:
                path = Path(dirpath) / filename
                if path.suffix.lower() not in extensions:
                    continue
                try:
                    rel = path.relative_to(root).as_posix()
                except ValueError:
                    rel = filename
                if any(fnmatch.fnmatch(rel, pat) for pat in exclude):
                    continue
                if path.is_symlink():
                    try:
                        target_path = path.resolve(strict=True)
                    except OSError:
                        status["unmatched"] += 1
                        self._unmatched(root, rel, "broken symlink")
                        continue
                    if not target_path.is_relative_to(root):
                        status["unmatched"] += 1
                        self._unmatched(root, rel, "symlink points outside source root")
                        continue
                subject = rel if target == "path" else filename
                match = pattern.search(subject)
                if not match:
                    status["unmatched"] += 1
                    self._unmatched(root, rel, "filename did not match pattern")
                    continue
                groups = match.groupdict()
                character = next((groups.get(k) for k in ("character", "char", "subject")
                                  if groups.get(k)), None)
                pose = next((groups.get(k) for k in ("pose", "pose_id") if groups.get(k)), None)
                variant = next((groups.get(k) for k in ("variant", "var", "variation")
                                if groups.get(k)), None)
                version = next((groups.get(k) for k in ("version", "ver", "attempt")
                                if groups.get(k)), None)
                character = character or source_character or self.config.default_character
                pose = pose or source_pose
                variant = variant or source_variant
                version = version or source_version
                if self._add(
                    path,
                    character=character,
                    pose=pose,
                    variant=variant,
                    version=version,
                    source=label,
                    base=root,
                ):
                    status["matched"] += 1
                if len(self.images) >= self.config.max_files:
                    self._warn(
                        f"stopped after {self.config.max_files} images; "
                        "raise max_files or narrow the roots"
                    )
                    return

    def scan(self) -> ScanResult:
        self._read_manifest()
        for index, source in enumerate(self.config.sources):
            if len(self.images) >= self.config.max_files:
                break
            try:
                self._scan_source(source, index)
            except Exception as exc:  # noqa: BLE001 - one bad source should not kill the board
                self._warn(f"source {index + 1}: {exc}")
        if not self.config.sources and not self.config.manifest_path.is_file():
            self._warn(
                "No sources and no manifest configured. "
                "Edit config.json (or create manifest.json) to point at your generations."
            )
        return ScanResult(
            images=self.images,
            warnings=self.warnings,
            sources=self.sources,
            unmatched=self.unmatched,
            unmatched_count=self.unmatched_count,
        )


class ThumbCache:
    def __init__(self, directory: Path, size: int, quality: int):
        self.directory = directory
        self.size = size
        self.quality = quality
        try:
            from PIL import Image, ImageOps  # noqa: F401
            self.pillow = True
        except Exception:  # pragma: no cover - Pillow is expected on this host
            self.pillow = False
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            print(f"lora-picker: cannot create thumbnail cache {self.directory}: {exc}",
                  file=sys.stderr)
            self.pillow = False

    def cache_path(self, image: dict[str, Any]) -> Path:
        name = f"{image['id']}-{image['mtime_ns']}-{self.size}-{self.quality}.webp"
        return self.directory / name

    def ensure(self, image: dict[str, Any]) -> Path | None:
        if not self.pillow:
            return None
        destination = self.cache_path(image)
        if destination.is_file():
            return destination
        try:
            from PIL import Image, ImageOps
            with Image.open(image["path"]) as img:
                img.seek(0)
                img = ImageOps.exif_transpose(img)
                if img.mode not in ("RGB", "RGBA"):
                    img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
                img.thumbnail((self.size, self.size), Image.Resampling.LANCZOS)
                tmp = destination.with_name(destination.name + f".{os.getpid()}.{threading.get_ident()}.tmp")
                try:
                    img.save(tmp, "WEBP", quality=self.quality, method=4)
                    os.chmod(tmp, 0o600)
                    os.replace(tmp, destination)
                finally:
                    try:
                        tmp.unlink()
                    except OSError:
                        pass
            return destination if destination.is_file() else None
        except Exception as exc:  # noqa: BLE001 - a bad image should not break the board
            print(f"lora-picker: thumbnail failed for {image['path']}: {exc}", file=sys.stderr)
            return None


class Library:
    def __init__(self, config: Config, *, autostart: bool = True):
        self.config = config
        self.config_mtime = self._config_mtime()
        self.lock = threading.RLock()
        self.images: dict[str, dict[str, Any]] = {}
        self.raw_images: list[dict[str, Any]] = []
        self.decisions: dict[str, str] = {}
        self.placements: dict[str, dict[str, str]] = {}
        self.mask_strokes: dict[str, list[dict[str, Any]]] = {}
        self.mask_categories: dict[str, list[str]] = {}
        self.warnings: list[str] = []
        self.config_warnings: list[str] = []
        self.sources: list[dict[str, Any]] = []
        self.unmatched: list[dict[str, str]] = []
        self.unmatched_count = 0
        self.scanning = False
        self.scan_token = 0
        self.prefetching = False
        self.rev = 0
        self.generated_at = 0.0
        self.last_scan_error: str | None = None
        self._prefetch_token = 0
        self._stop = threading.Event()
        self.db_path = config.data_dir / "decisions.db"
        self.db_ok = self._init_db()
        self.thumb_cache = ThumbCache(config.cache_dir, config.thumbnail_size,
                                      config.thumbnail_quality)

        self.char_order: list[str] = []
        self.char_labels: dict[str, str] = {}
        self.char_aliases: dict[str, str] = {}
        self.pose_maps: dict[str, dict[str, Any]] = {}
        self.variant_order: dict[str, list[str]] = {}
        self.variant_labels: dict[tuple[str, str], str] = {}
        self.variant_aliases: dict[tuple[str, str], str] = {}
        self.reference_files: dict[str, Path] = {}
        self.references_by_char: dict[str, list[dict[str, Any]]] = {}
        self.reference_warnings: list[str] = []
        self.fix_flag_defs: list[dict[str, Any]] = []
        self._build_maps()
        self._build_references()
        self._load_decisions()
        self._load_placements()
        self._load_mask_strokes()
        if autostart:
            self.start_scan()

    # -- configuration maps ---------------------------------------------
    def _config_mtime(self) -> int:
        try:
            return self.config.path.stat().st_mtime_ns
        except OSError:
            return 0

    def config_changed(self) -> bool:
        return self._config_mtime() != self.config_mtime

    def reload_config(self) -> str | None:
        """Re-read config.json in place, keeping the bound host/port.

        Returns an error string if the new config is unusable; the old config
        stays active in that case.
        """
        try:
            new_config = load_config(self.config.path)
        except SystemExit as exc:
            return str(exc)
        except Exception as exc:  # noqa: BLE001
            return str(exc)
        new_config.host = self.config.host
        new_config.port = self.config.port
        with self.lock:
            self._prefetch_token += 1
            self.scan_token += 1
            self.scanning = False
            self.config = new_config
            self.config_mtime = self._config_mtime()
            self.config_warnings = []
            self.char_order = []
            self.char_labels = {}
            self.char_aliases = {}
            self.pose_maps = {}
            self.variant_order = {}
            self.variant_labels = {}
            self.variant_aliases = {}
            self.reference_files = {}
            self.references_by_char = {}
            self.fix_flag_defs = []
            self._build_maps()
            self._build_references()
            self.thumb_cache = ThumbCache(
                new_config.cache_dir, new_config.thumbnail_size, new_config.thumbnail_quality
            )
            new_db_path = new_config.data_dir / "decisions.db"
            if new_db_path != self.db_path:
                self.db_path = new_db_path
                self.db_ok = self._init_db()
                self._load_decisions()
                self._load_placements()
                self._load_mask_strokes()
        return None

    def _build_pose_map(self, poses: list[dict[str, Any]],
                        scope: str = "") -> dict[str, Any]:
        pose_map: dict[str, Any] = {
            "order": [], "labels": {}, "display": {}, "aliases": {}, "skeletons": {},
        }
        for pose in poses:
            key = pose["key"]
            if key not in pose_map["order"]:
                pose_map["order"].append(key)
            pose_map["labels"].setdefault(key, pose["label"])
            pose_map["display"].setdefault(key, pose["id"])
            for alias in [pose["id"], *pose["aliases"]]:
                pose_map["aliases"][norm_key(alias)] = key
            if pose.get("skeleton"):
                path = expand_path(pose["skeleton"], self.config.base)
                if path.is_file():
                    pose_map["skeletons"][key] = path
                else:
                    self.config_warnings.append(
                        f"{scope}pose {pose['id']}: skeleton not found: {path}"
                    )
        return pose_map

    def _build_maps(self) -> None:
        for char in self.config.characters:
            cid = char["id"]
            if cid not in self.char_order:
                self.char_order.append(cid)
            self.char_labels.setdefault(cid, char["label"])
            for alias in [cid, *char["aliases"]]:
                self.char_aliases[norm_char(alias)] = cid
            for variant in char["variants"]:
                key = variant["key"]
                self.variant_labels[(cid, key)] = variant["label"]
                for alias in [variant["id"], *variant["aliases"]]:
                    self.variant_aliases[(cid, norm_key(alias))] = key

        global_variants = self.config.variants
        for variant in global_variants:
            key = variant["key"]
            for cid in self.char_order:
                self.variant_labels.setdefault((cid, key), variant["label"])
                for alias in [variant["id"], *variant["aliases"]]:
                    self.variant_aliases.setdefault((cid, norm_key(alias)), key)

        default_pose_map = self._build_pose_map(self.config.poses)
        self.pose_maps[""] = default_pose_map
        for char in self.config.characters:
            if char["poses"]:
                self.pose_maps[char["id"]] = self._build_pose_map(
                    char["poses"], f"{char['label']}: "
                )
            else:
                self.pose_maps[char["id"]] = default_pose_map

        self.fix_flag_defs = []
        seen_ids: set[str] = set()
        seen_keys: dict[str, str] = {}
        for flag in self.config.fix_flags:
            flag_id = flag["id"]
            if flag_id in seen_ids:
                self.config_warnings.append(f"duplicate fix flag id: {flag_id}")
                continue
            seen_ids.add(flag_id)
            key = flag["key"]
            if key and key in RESERVED_FLAG_KEYS:
                self.config_warnings.append(
                    f"fix flag {flag_id}: key {key!r} is reserved by the picker"
                )
                key = ""
            elif key and key in seen_keys:
                self.config_warnings.append(
                    f"fix flag {flag_id}: key {key!r} already used by {seen_keys[key]}"
                )
                key = ""
            elif key and len(key) != 1:
                self.config_warnings.append(
                    f"fix flag {flag_id}: key {key!r} must be a single character"
                )
                key = ""
            if key:
                seen_keys[key] = flag_id
            color = norm_hex_color(flag.get("color"))
            if not color:
                if flag.get("color"):
                    self.config_warnings.append(
                        f"fix flag {flag_id}: color {flag['color']!r} is not #rrggbb; "
                        "using the next default"
                    )
                color = FIX_FLAG_COLORS[len(self.fix_flag_defs) % len(FIX_FLAG_COLORS)]
            self.fix_flag_defs.append({**flag, "key": key, "color": color})

    def _reference_entry(self, path: Path, label: str,
                         variants: list[str] | None = None) -> dict[str, Any] | None:
        try:
            if not path.is_file() or path.suffix.lower() not in IMAGE_EXTS:
                return None
            stat = path.stat()
        except OSError:
            return None
        ref_id = hashlib.sha1(str(path.resolve()).encode("utf-8")).hexdigest()[:20]
        self.reference_files[ref_id] = path.resolve()
        return {
            "id": ref_id,
            "label": label or path.stem,
            "path": str(path.resolve()),
            "variants": list(variants or []),
            "mtime": stat.st_mtime,
            "mtime_ns": stat.st_mtime_ns,
        }

    def _resolve_references(self, items: list[dict[str, Any]], character: str,
                            label_prefix: str = "") -> list[dict[str, Any]]:
        result = []
        seen = set()
        for item in items:
            path = expand_path(item["path"], self.config.base)
            label = item.get("label") or path.stem
            if label_prefix:
                label = f"{label_prefix} · {label}"
            bound: list[str] = []
            for raw in item.get("variants") or []:
                key = self.variant_aliases.get((character, norm_key(raw)), norm_key(raw))
                if key and key not in bound:
                    bound.append(key)
            entry = self._reference_entry(path, label, bound)
            if not entry:
                self.reference_warnings.append(f"master reference not found: {path}")
                continue
            if entry["id"] in seen:
                continue
            seen.add(entry["id"])
            result.append(entry)
        return result

    def _discover_references(self, character: str) -> list[dict[str, Any]]:
        roots = [self.config.base]
        for source in self.config.sources:
            raw_root = source.get("root") or source.get("path")
            if raw_root:
                try:
                    roots.append(expand_path(raw_root, self.config.base))
                except Exception:  # noqa: BLE001 - a bad source must not break refs
                    continue
        candidates = []
        safe = character.replace("/", "-")
        seen_roots = set()
        for root in roots:
            try:
                key = str(root.resolve())
            except OSError:
                key = str(root)
            if key in seen_roots:
                continue
            seen_roots.add(key)
            for root_name in ("references", "reference", "refs", "master-reference"):
                candidates.append(root / root_name / safe)
                candidates.append(root / root_name)
        for directory in candidates:
            if not directory.is_dir():
                continue
            files = sorted(
                (p for p in directory.iterdir()
                 if p.is_file() and p.suffix.lower() in IMAGE_EXTS),
                key=lambda p: natural_key(p.name),
            )
            if not files:
                continue
            result = []
            for path in files[:24]:
                entry = self._reference_entry(path, path.stem)
                if entry:
                    result.append(entry)
            if result:
                return result
        return []

    def _build_references(self) -> None:
        self.reference_files = {}
        self.references_by_char = {}
        self.reference_warnings = []
        for char in self.config.characters:
            items = char.get("references") or self.config.references
            refs = self._resolve_references(items, char["id"]) if items else []
            if not refs:
                refs = self._discover_references(char["id"])
            if refs:
                self.references_by_char[char["id"]] = refs

    def _init_db(self) -> bool:
        try:
            self.config.data_dir.mkdir(parents=True, exist_ok=True)
            allowed = ",".join(f"'{value}'" for value in DECISION_VALUES)
            with sqlite3.connect(self.db_path) as con:
                con.execute("PRAGMA journal_mode=WAL")
                con.execute(
                    "CREATE TABLE IF NOT EXISTS decisions ("
                    "id TEXT PRIMARY KEY, path TEXT NOT NULL, "
                    f"decision TEXT NOT NULL CHECK(decision IN ({allowed})), "
                    "updated_at INTEGER NOT NULL)"
                )
                row = con.execute(
                    "SELECT sql FROM sqlite_master WHERE type='table' AND name='decisions'"
                ).fetchone()
                if row and not all(f"'{value}'" in (row[0] or "") for value in DECISION_VALUES):
                    # Older databases allowed fewer decisions. Rebuild once,
                    # preserving every existing row.
                    con.execute("DROP TABLE IF EXISTS decisions_new")
                    con.execute(
                        "CREATE TABLE decisions_new ("
                        "id TEXT PRIMARY KEY, path TEXT NOT NULL, "
                        f"decision TEXT NOT NULL CHECK(decision IN ({allowed})), "
                        "updated_at INTEGER NOT NULL)"
                    )
                    con.execute(
                        "INSERT INTO decisions_new (id, path, decision, updated_at) "
                        "SELECT id, path, decision, updated_at FROM decisions"
                    )
                    con.execute("DROP TABLE decisions")
                    con.execute("ALTER TABLE decisions_new RENAME TO decisions")
                con.execute("CREATE INDEX IF NOT EXISTS idx_decisions_path ON decisions(path)")
                con.execute(
                    "CREATE TABLE IF NOT EXISTS placements ("
                    "id TEXT PRIMARY KEY, path TEXT NOT NULL, character TEXT NOT NULL, "
                    "pose TEXT NOT NULL, variant TEXT NOT NULL, updated_at INTEGER NOT NULL)"
                )
                con.execute("CREATE INDEX IF NOT EXISTS idx_placements_path ON placements(path)")
                con.execute(
                    "CREATE TABLE IF NOT EXISTS mask_strokes ("
                    "id TEXT PRIMARY KEY, path TEXT NOT NULL, strokes TEXT NOT NULL, "
                    "categories TEXT, updated_at INTEGER NOT NULL)"
                )
                mask_columns = {
                    row[1] for row in con.execute("PRAGMA table_info(mask_strokes)")
                }
                if "categories" not in mask_columns:
                    con.execute(
                        "ALTER TABLE mask_strokes ADD COLUMN categories TEXT"
                    )
            return True
        except (OSError, sqlite3.Error) as exc:
            print(f"lora-picker: decisions are read-only ({exc})", file=sys.stderr)
            return False

    def _load_decisions(self) -> None:
        if not self.db_ok:
            return
        try:
            with sqlite3.connect(self.db_path) as con:
                rows = con.execute("SELECT id, decision FROM decisions").fetchall()
            self.decisions = {str(i): str(d) for i, d in rows}
        except sqlite3.Error as exc:
            print(f"lora-picker: cannot load decisions: {exc}", file=sys.stderr)

    def _load_placements(self) -> None:
        if not self.db_ok:
            return
        try:
            with sqlite3.connect(self.db_path) as con:
                rows = con.execute(
                    "SELECT id, character, pose, variant FROM placements"
                ).fetchall()
            self.placements = {
                str(i): {"character": str(c), "pose": str(p), "variant": str(v)}
                for i, c, p, v in rows
            }
        except sqlite3.Error as exc:
            print(f"lora-picker: cannot load placements: {exc}", file=sys.stderr)

    def _load_mask_strokes(self) -> None:
        if not self.db_ok:
            return
        try:
            with sqlite3.connect(self.db_path) as con:
                rows = con.execute(
                    "SELECT id, strokes, categories FROM mask_strokes"
                ).fetchall()
            loaded: dict[str, list[dict[str, Any]]] = {}
            categories: dict[str, list[str]] = {}
            for image_id, text, category_text in rows:
                try:
                    strokes = json.loads(text)
                except (TypeError, json.JSONDecodeError):
                    strokes = []
                if not isinstance(strokes, list) or not strokes:
                    continue
                if category_text is None:
                    # Rows from before category summaries existed: derive them
                    # from the strokes so existing masks stay visible.
                    cats = sorted({
                        str(stroke.get("flag"))
                        for stroke in strokes
                        if isinstance(stroke, dict) and stroke.get("flag")
                    })
                else:
                    try:
                        cats = json.loads(category_text)
                    except (TypeError, json.JSONDecodeError):
                        cats = None
                    if not isinstance(cats, list):
                        cats = sorted({
                            str(stroke.get("flag"))
                            for stroke in strokes
                            if isinstance(stroke, dict) and stroke.get("flag")
                        })
                    else:
                        cats = [str(item) for item in cats if str(item).strip()]
                loaded[str(image_id)] = strokes
                categories[str(image_id)] = sorted(set(cats))
            self.mask_strokes = loaded
            self.mask_categories = categories
        except sqlite3.Error as exc:
            print(f"lora-picker: cannot load mask strokes: {exc}", file=sys.stderr)

    # -- scan ------------------------------------------------------------
    def start_scan(self) -> bool:
        with self.lock:
            if self.scanning:
                return False
            self.scanning = True
            self.scan_token += 1
            token = self.scan_token
        threading.Thread(target=self._scan_worker, args=(token,),
                         name="lora-scan", daemon=True).start()
        return True

    def scan_now(self) -> None:
        with self.lock:
            self.scan_token += 1
            token = self.scan_token
            self.scanning = True
        self._scan_worker(token)

    def _scan_worker(self, token: int) -> None:
        try:
            result = Scanner(self.config).scan()
            with self.lock:
                if token != self.scan_token:
                    return
                self._apply(result)
                self._build_references()
                self.scanning = False
                self.last_scan_error = None
                self.rev += 1
                self.generated_at = time.time()
            self._start_prefetch()
        except Exception as exc:  # noqa: BLE001 - surface the failure in the UI
            with self.lock:
                if token != self.scan_token:
                    return
                self.scanning = False
                self.last_scan_error = str(exc)
                self.warnings.append(f"scan failed: {exc}")
                self.rev += 1
            print(f"lora-picker: scan failed: {exc}", file=sys.stderr)
            traceback.print_exc()

    def _resolve_character(self, value: Any) -> str:
        raw = str(value or "default")
        return self.char_aliases.get(norm_char(raw), norm_char(raw) or "default")

    def _pose_map_for(self, character: str | None) -> dict[str, Any]:
        if character and character in self.pose_maps:
            return self.pose_maps[character]
        return self.pose_maps.get("", {})

    def pose_label(self, character: str | None, key: str) -> str:
        label = self._pose_map_for(character)["labels"].get(key)
        if label:
            return label
        return f"Pose {int(key):02d}" if key.isdigit() else pretty(key)

    def pose_display(self, character: str | None, key: str) -> str:
        return self._pose_map_for(character)["display"].get(key, key)

    def pose_skeleton(self, character: str | None, key: str) -> Path | None:
        return self._pose_map_for(character)["skeletons"].get(key)

    def _resolve_pose(self, character: str, value: Any) -> str:
        raw = str(value)
        aliases = self._pose_map_for(character)["aliases"]
        return aliases.get(norm_key(raw), norm_key(raw))

    def _resolve_variant(self, character: str, value: Any) -> str:
        raw = norm_key(value)
        return self.variant_aliases.get((character, raw), raw)

    def _apply(self, result: ScanResult) -> None:
        self.raw_images = result.images
        self.warnings = [*self.config_warnings, *result.warnings]
        self.sources = result.sources
        self.unmatched = result.unmatched
        self.unmatched_count = result.unmatched_count
        images: dict[str, dict[str, Any]] = {}
        for image in result.images:
            image = dict(image)
            image["character"] = self._resolve_character(image["character"])
            original_pose = self._resolve_pose(image["character"], image["pose"])
            original_variant = self._resolve_variant(image["character"], image["variant"])
            image["original_pose"] = original_pose
            image["original_variant"] = original_variant
            image["pose"] = original_pose
            image["variant"] = original_variant
            image["reassigned"] = False
            placement = self.placements.get(image["id"])
            if placement and placement.get("character") == image["character"]:
                target_pose = self._resolve_pose(image["character"], placement["pose"])
                target_variant = self._resolve_variant(
                    image["character"], placement["variant"]
                )
                image["pose"] = target_pose
                image["variant"] = target_variant
                image["reassigned"] = (
                    target_pose != original_pose or target_variant != original_variant
                )
            image["decision"] = self.decisions.get(image["id"])
            known_masks = set(self.mask_categories.get(image["id"], []))
            image["mask_categories"] = [
                flag["id"] for flag in self.fix_flag_defs if flag["id"] in known_masks
            ]
            image["masked"] = bool(image["mask_categories"])
            images[image["id"]] = image
            # Keep metadata for discovered entities so the UI can name them.
            if image["character"] not in self.char_labels:
                self.char_labels[image["character"]] = pretty(image["character"])
                for variant in self.config.variants:
                    self.variant_labels.setdefault(
                        (image["character"], variant["key"]), variant["label"]
                    )
            if (image["character"], image["variant"]) not in self.variant_labels:
                key = image["variant"]
                if key.isdigit():
                    label = f"Variant {int(key)}"
                elif len(key) == 1:
                    label = key.upper()
                else:
                    label = pretty(key)
                self.variant_labels[(image["character"], key)] = label
        self.images = images

    def _start_prefetch(self) -> None:
        with self.lock:
            self._prefetch_token += 1
            token = self._prefetch_token
            images = sorted(self.images.values(), key=lambda i: i["mtime"], reverse=True)
            if not images:
                self.prefetching = False
                return
            self.prefetching = True

        def worker() -> None:
            try:
                for image in images:
                    if self._stop.is_set() or token != self._prefetch_token:
                        return
                    if not self.thumb_cache.cache_path(image).is_file():
                        self.thumb_cache.ensure(image)
            finally:
                with self.lock:
                    if token == self._prefetch_token:
                        self.prefetching = False

        threading.Thread(target=worker, name="lora-prefetch", daemon=True).start()

    # -- decisions -------------------------------------------------------
    def set_decision(self, image_id: str, decision: str | None) -> dict[str, Any]:
        if decision in ("", "clear", "none", "null"):
            decision = None
        if decision is not None:
            decision = str(decision).lower()
        if decision is not None and decision not in DECISION_SET:
            raise ValueError(
                "decision must be 'keep', 'candidate', 'fix', 'blooper', "
                "'reject', or null"
            )
        with self.lock:
            image = self.images.get(image_id)
            if image is None:
                raise KeyError(image_id)
            if self.db_ok:
                try:
                    with sqlite3.connect(self.db_path) as con:
                        if decision is None:
                            con.execute("DELETE FROM decisions WHERE id = ?", (image_id,))
                        else:
                            con.execute(
                                "INSERT INTO decisions (id, path, decision, updated_at) "
                                "VALUES (?, ?, ?, ?) "
                                "ON CONFLICT(id) DO UPDATE SET "
                                "path=excluded.path, decision=excluded.decision, "
                                "updated_at=excluded.updated_at",
                                (image_id, image["path"], decision, int(time.time())),
                            )
                except sqlite3.Error as exc:
                    raise RuntimeError(f"could not save decision: {exc}") from exc
            if decision is None:
                self.decisions.pop(image_id, None)
            else:
                self.decisions[image_id] = decision
            image["decision"] = decision
            self.rev += 1
            return dict(image)

    # -- fix masks -------------------------------------------------------
    def mask_strokes_for(self, image_id: str) -> list[dict[str, Any]]:
        with self.lock:
            image = self.images.get(image_id)
            if image is None:
                raise KeyError(image_id)
            return [dict(stroke) for stroke in self.mask_strokes.get(image_id, [])]

    def _normalize_mask_strokes(self, strokes: Any) -> list[dict[str, Any]]:
        if not isinstance(strokes, list):
            raise ValueError("strokes must be a list")
        if len(strokes) > MAX_MASK_STROKES:
            raise ValueError(f"too many mask strokes (max {MAX_MASK_STROKES})")
        known = {flag["id"] for flag in self.fix_flag_defs}
        normalized: list[dict[str, Any]] = []
        total_points = 0
        for index, raw in enumerate(strokes, start=1):
            if not isinstance(raw, dict):
                raise ValueError(f"stroke {index}: expected an object")
            flag = str(raw.get("flag") or "").strip()
            if flag not in known:
                raise ValueError(f"stroke {index}: unknown mask category {flag!r}")
            erase = bool(raw.get("erase", False))
            try:
                size = float(raw.get("size", 1))
            except (TypeError, ValueError):
                raise ValueError(f"stroke {index}: brush size must be a number") from None
            if not math.isfinite(size):
                raise ValueError(f"stroke {index}: brush size must be finite")
            size = min(float(MAX_MASK_STROKE_SIZE), max(1.0, size))
            points_raw = raw.get("points")
            if not isinstance(points_raw, list) or not points_raw:
                raise ValueError(f"stroke {index}: points must be a non-empty list")
            points: list[list[float]] = []
            for point in points_raw:
                if not isinstance(point, (list, tuple)) or len(point) != 2:
                    raise ValueError(f"stroke {index}: each point must be [x, y]")
                try:
                    x = float(point[0])
                    y = float(point[1])
                except (TypeError, ValueError):
                    raise ValueError(f"stroke {index}: points must be numbers") from None
                if not (math.isfinite(x) and math.isfinite(y)):
                    raise ValueError(f"stroke {index}: points must be finite")
                points.append([x, y])
            total_points += len(points)
            if total_points > MAX_MASK_POINTS:
                raise ValueError(f"too many mask points (max {MAX_MASK_POINTS})")
            normalized.append({"flag": flag, "erase": erase, "size": size, "points": points})
        return normalized

    def _draw_mask_strokes(self, mask: Any, strokes: list[dict[str, Any]]) -> None:
        from PIL import ImageDraw
        draw = ImageDraw.Draw(mask)
        width, height = mask.size
        for stroke in strokes:
            points = [
                (
                    min(max(x, 0.0), max(width - 0.001, 0.0)),
                    min(max(y, 0.0), max(height - 0.001, 0.0)),
                )
                for x, y in stroke["points"]
            ]
            if not points:
                continue
            radius = max(0.5, float(stroke["size"]) / 2.0)
            fill = 0 if stroke["erase"] else 255
            if len(points) == 1:
                x, y = points[0]
                draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=fill)
                continue
            draw.line(points, fill=fill, width=max(1, int(round(radius * 2))), joint="curve")
            for x, y in (points[0], points[-1]):
                draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=fill)

    def _export_masks(self, image: dict[str, Any], strokes: list[dict[str, Any]]) -> dict[str, Any]:
        from PIL import Image, ImageChops, ImageColor, ImageOps
        safe_char = re.sub(
            r"[^A-Za-z0-9._-]+", "-", str(image.get("character") or "default")
        ).strip("-") or "default"
        directory = self.config.mask_export_dir / safe_char
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        base = re.sub(
            r"[^A-Za-z0-9._-]+", "-", Path(image["name"]).stem
        ).strip("-") or str(image["id"])
        for stale in directory.glob(f"{base}__mask*.png"):
            try:
                stale.unlink()
            except OSError:
                pass
        files: list[str] = []
        if not strokes:
            return {"files": files, "dir": str(directory), "categories": []}
        with Image.open(image["path"]) as source:
            original = ImageOps.exif_transpose(source)
            original.load()
            size = original.size
            if original.mode != "RGBA":
                original = original.convert("RGBA")
        per_flag: list[tuple[dict[str, Any], Any]] = []
        for flag in self.fix_flag_defs:
            flag_strokes = [stroke for stroke in strokes if stroke["flag"] == flag["id"]]
            if not flag_strokes:
                continue
            mask = Image.new("L", size, 0)
            self._draw_mask_strokes(mask, flag_strokes)
            if mask.getbbox() is None:
                continue  # painted then fully erased
            per_flag.append((flag, mask))
        if not per_flag:
            return {"files": files, "dir": str(directory), "categories": []}
        combined = per_flag[0][1].copy()
        for _, mask in per_flag[1:]:
            combined = ImageChops.lighter(combined, mask)
        # Additive color preview: overlapping layers blend instead of painting
        # the last category over the earlier ones.
        color_mask = Image.new("RGB", size, (0, 0, 0))
        black = Image.new("RGB", size, (0, 0, 0))
        for flag, mask in per_flag:
            color = ImageColor.getrgb(flag["color"])[:3]
            layer = Image.new("RGB", size, color)
            color_mask = ImageChops.add(color_mask, Image.composite(layer, black, mask))
        masked = original.copy()
        # ComfyUI's mask editor writes the mask into alpha: the masked area is
        # transparent in the exported "painted out" image.
        masked.putalpha(ImageChops.invert(combined))

        def write(name: str, img: Any) -> None:
            destination = directory / name
            temp = destination.with_name(
                destination.name + f".{os.getpid()}.{threading.get_ident()}.tmp"
            )
            try:
                img.save(temp, "PNG")
                os.chmod(temp, 0o600)
                os.replace(temp, destination)
            finally:
                try:
                    temp.unlink()
                except OSError:
                    pass
            files.append(str(destination))

        for flag, mask in per_flag:
            flag_name = re.sub(
                r"[^A-Za-z0-9._-]+", "-", str(flag["id"])
            ).strip("-") or "flag"
            write(f"{base}__mask_{flag_name}.png", mask)
        write(f"{base}__mask.png", combined)
        write(f"{base}__mask_color.png", color_mask)
        write(f"{base}__masked.png", masked)
        return {
            "files": files,
            "dir": str(directory),
            "categories": [flag["id"] for flag, _ in per_flag],
        }

    def save_mask(self, image_id: str, strokes: Any) -> dict[str, Any]:
        normalized = self._normalize_mask_strokes(strokes)
        with self.lock:
            image = self.images.get(image_id)
            if image is None:
                raise KeyError(image_id)
            exported = self._export_masks(image, normalized)
            categories = exported["categories"]
            if self.db_ok:
                try:
                    with sqlite3.connect(self.db_path) as con:
                        if normalized:
                            con.execute(
                                "INSERT INTO mask_strokes "
                                "(id, path, strokes, categories, updated_at) "
                                "VALUES (?, ?, ?, ?, ?) "
                                "ON CONFLICT(id) DO UPDATE SET path=excluded.path, "
                                "strokes=excluded.strokes, categories=excluded.categories, "
                                "updated_at=excluded.updated_at",
                                (
                                    image_id,
                                    image["path"],
                                    json.dumps(normalized, separators=(",", ":")),
                                    json.dumps(categories, separators=(",", ":")),
                                    int(time.time()),
                                ),
                            )
                        else:
                            con.execute("DELETE FROM mask_strokes WHERE id = ?", (image_id,))
                except sqlite3.Error as exc:
                    raise RuntimeError(f"could not save mask strokes: {exc}") from exc
            if normalized:
                self.mask_strokes[image_id] = normalized
            else:
                self.mask_strokes.pop(image_id, None)
            if categories:
                self.mask_categories[image_id] = list(categories)
            else:
                self.mask_categories.pop(image_id, None)
            image["masked"] = bool(categories)
            image["mask_categories"] = list(categories)
            self.rev += 1
            return {
                "id": image_id,
                "masked": bool(categories),
                "mask_categories": list(categories),
                "strokes": len(normalized),
                "files": exported["files"],
                "dir": exported["dir"],
            }

    def move_placement(self, image_id: str, pose: Any, variant: Any) -> dict[str, Any]:
        with self.lock:
            image = self.images.get(image_id)
            if image is None:
                raise KeyError(image_id)
            target_pose = self._resolve_pose(image["character"], pose)
            target_variant = self._resolve_variant(image["character"], variant)
            if not target_pose or not target_variant:
                raise ValueError("pose and variant are required")
            if (target_pose == image.get("original_pose")
                    and target_variant == image.get("original_variant")):
                return self._clear_placement_locked(image)
            if self.db_ok:
                try:
                    with sqlite3.connect(self.db_path) as con:
                        con.execute(
                            "INSERT INTO placements "
                            "(id, path, character, pose, variant, updated_at) "
                            "VALUES (?, ?, ?, ?, ?, ?) "
                            "ON CONFLICT(id) DO UPDATE SET "
                            "path=excluded.path, character=excluded.character, "
                            "pose=excluded.pose, variant=excluded.variant, "
                            "updated_at=excluded.updated_at",
                            (image_id, image["path"], image["character"],
                             target_pose, target_variant, int(time.time())),
                        )
                except sqlite3.Error as exc:
                    raise RuntimeError(f"could not save placement: {exc}") from exc
            self.placements[image_id] = {
                "character": image["character"],
                "pose": target_pose,
                "variant": target_variant,
            }
            image["pose"] = target_pose
            image["variant"] = target_variant
            image["reassigned"] = True
            self.rev += 1
            return {
                "id": image_id,
                "pose": target_pose,
                "variant": target_variant,
                "reassigned": True,
            }

    def _clear_placement_locked(self, image: dict[str, Any]) -> dict[str, Any]:
        image_id = image["id"]
        if self.db_ok:
            try:
                with sqlite3.connect(self.db_path) as con:
                    con.execute("DELETE FROM placements WHERE id = ?", (image_id,))
            except sqlite3.Error as exc:
                raise RuntimeError(f"could not clear placement: {exc}") from exc
        self.placements.pop(image_id, None)
        image["pose"] = image.get("original_pose", image["pose"])
        image["variant"] = image.get("original_variant", image["variant"])
        image["reassigned"] = False
        self.rev += 1
        return {
            "id": image_id,
            "pose": image["pose"],
            "variant": image["variant"],
            "reassigned": False,
        }

    def clear_placement(self, image_id: str) -> dict[str, Any]:
        with self.lock:
            image = self.images.get(image_id)
            if image is None:
                raise KeyError(image_id)
            return self._clear_placement_locked(image)

    # -- snapshot --------------------------------------------------------
    def _attempts_for(self, images: list[dict[str, Any]]) -> list[dict[str, Any]]:
        def version_key(image: dict[str, Any]) -> tuple[Any, ...]:
            if image.get("version_num") is not None:
                return (0, image["version_num"], image["mtime"], image["name"])
            return (1, image["mtime"], image["name"])

        chronological = sorted(images, key=version_key)
        latest_id = chronological[-1]["id"] if chronological else None

        decision_rank = {
            "keep": 0,
            "candidate": 1,
            "fix": 2,
            "blooper": 3,
            "reject": 5,
        }

        def ranked_key(image: dict[str, Any]) -> tuple[Any, ...]:
            rank = decision_rank.get(image.get("decision"), 4)
            return (rank, *version_key(image))

        result = []
        for index, image in enumerate(sorted(images, key=ranked_key), start=1):
            item = {
                "id": image["id"],
                "name": image["name"],
                "path": image["path"],
                "version": image["version"],
                "version_num": image["version_num"],
                "version_label": version_label(image["version"], index),
                "mtime": image["mtime"],
                "mtime_iso": image["mtime_iso"],
                "size": image["size"],
                "decision": image["decision"],
                "mask_categories": list(image.get("mask_categories") or []),
                "masked": bool(image.get("masked")),
                "latest": image["id"] == latest_id,
                "thumb": f"/api/image/{image['id']}?size=thumb&m={image['mtime_ns']}",
                "full": f"/api/image/{image['id']}?size=full&m={image['mtime_ns']}",
                "pose": image["pose"],
                "variant": image["variant"],
                "character": image["character"],
                "source": image["source"],
                "reassigned": bool(image.get("reassigned")),
                "original_pose": image.get("original_pose"),
                "original_variant": image.get("original_variant"),
            }
            result.append(item)
        return result

    def _variant_defs(self, character: str,
                      discovered: set[str]) -> list[dict[str, Any]]:
        configured: list[dict[str, Any]] = []
        char = self.config.character(character)
        if char:
            configured = list(char["variants"])
        if not configured:
            configured = list(self.config.variants)
        configured_keys = [v["key"] for v in configured]
        overlap = bool(set(configured_keys) & discovered)
        keys: list[str] = []
        if configured and (overlap or not discovered):
            keys = list(configured_keys)
        keys.extend(sorted(discovered - set(keys), key=natural_key))
        if not keys:
            keys = ["a", "b", "c"]
        result = []
        for key in keys:
            label = self.variant_labels.get((character, key))
            if not label:
                label = f"Variant {int(key)}" if key.isdigit() else (
                    key.upper() if len(key) == 1 else pretty(key))
            result.append({"id": key, "key": key, "label": label})
        return result

    def skeleton_url(self, character: str | None, pose_key: str) -> str:
        path = self.pose_skeleton(character, pose_key)
        query = f"character={quote(character or '', safe='')}"
        if path:
            try:
                version = path.stat().st_mtime_ns
            except OSError:
                version = 0
            return f"/api/skeleton/{quote(pose_key)}?{query}&v={version}"
        return f"/api/skeleton/{quote(pose_key)}?{query}"

    def snapshot(self, requested_character: str | None = None) -> dict[str, Any]:
        with self.lock:
            images = list(self.images.values())
            char_stats: dict[str, dict[str, Any]] = {}
            for image in images:
                stats = char_stats.setdefault(image["character"], {
                    "id": image["character"],
                    "label": self.char_labels.get(image["character"], pretty(image["character"])),
                    "count": 0, "kept": 0, "rejected": 0, "bloopers": 0,
                    "candidates": 0, "fixes": 0,
                })
                stats["count"] += 1
                if image["decision"] == "keep":
                    stats["kept"] += 1
                elif image["decision"] == "reject":
                    stats["rejected"] += 1
                elif image["decision"] == "blooper":
                    stats["bloopers"] += 1
                elif image["decision"] == "candidate":
                    stats["candidates"] += 1
                elif image["decision"] == "fix":
                    stats["fixes"] += 1

            char_order: list[str] = []
            for char in self.config.characters:
                char_order.append(char["id"])
            for cid in sorted(char_stats, key=natural_key):
                if cid not in char_order:
                    char_order.append(cid)
            characters = []
            for cid in char_order:
                stats = char_stats.get(cid) or {
                    "id": cid,
                    "label": self.char_labels.get(cid, pretty(cid)),
                    "count": 0, "kept": 0, "rejected": 0, "bloopers": 0,
                    "candidates": 0, "fixes": 0,
                }
                characters.append(stats)

            selected = self._resolve_character(requested_character) if requested_character else None
            if not selected or selected not in {c["id"] for c in characters}:
                if characters:
                    selected = characters[0]["id"]
                else:
                    selected = None

            selected_images = [i for i in images if i["character"] == selected] if selected else []
            if selected and selected not in self.references_by_char:
                discovered = self._discover_references(selected)
                if discovered:
                    self.references_by_char[selected] = discovered
            selected_references = self.references_by_char.get(selected, []) if selected else []
            references_payload = [
                {
                    "id": ref["id"],
                    "label": ref["label"],
                    "path": ref["path"],
                    "variants": list(ref.get("variants") or []),
                    "url": f"/api/reference/{ref['id']}?v={ref['mtime_ns']}",
                }
                for ref in selected_references
            ]
            selected_set = {i["pose"] for i in selected_images}

            pose_map = self._pose_map_for(selected)
            pose_keys: list[str] = list(pose_map["order"])
            for key in sorted(selected_set, key=natural_key):
                if key not in pose_keys:
                    pose_keys.append(key)
            if not pose_keys:
                pose_keys = sorted(selected_set, key=natural_key)

            poses = []
            for pose_key in pose_keys:
                pose_images = [i for i in selected_images if i["pose"] == pose_key]
                discovered_variants = {i["variant"] for i in pose_images}
                variant_defs = self._variant_defs(selected, discovered_variants) if selected else []
                variants = []
                for variant in variant_defs:
                    attempts_source = [i for i in pose_images if i["variant"] == variant["key"]]
                    attempts = self._attempts_for(attempts_source)
                    kept = sum(1 for a in attempts if a["decision"] == "keep")
                    rejected = sum(1 for a in attempts if a["decision"] == "reject")
                    bloopers = sum(1 for a in attempts if a["decision"] == "blooper")
                    candidates = sum(1 for a in attempts if a["decision"] == "candidate")
                    fixes = sum(1 for a in attempts if a["decision"] == "fix")
                    undecided = sum(1 for a in attempts_source if image_is_undecided(a))
                    variants.append({
                        "id": variant["id"],
                        "key": variant["key"],
                        "label": variant["label"],
                        "total": len(attempts),
                        "kept": kept,
                        "rejected": rejected,
                        "bloopers": bloopers,
                        "candidates": candidates,
                        "fixes": fixes,
                        "undecided": undecided,
                        "attempts": attempts,
                    })
                kept = sum(v["kept"] for v in variants)
                rejected = sum(v["rejected"] for v in variants)
                bloopers = sum(v["bloopers"] for v in variants)
                candidates = sum(v["candidates"] for v in variants)
                fixes = sum(v["fixes"] for v in variants)
                undecided = sum(v["undecided"] for v in variants)
                total = sum(v["total"] for v in variants)
                poses.append({
                    "id": self.pose_display(selected, pose_key),
                    "key": pose_key,
                    "label": self.pose_label(selected, pose_key),
                    "skeleton": self.skeleton_url(selected, pose_key),
                    "total": total,
                    "kept": kept,
                    "rejected": rejected,
                    "bloopers": bloopers,
                    "candidates": candidates,
                    "fixes": fixes,
                    "undecided": undecided,
                    "variants": variants,
                })

            total = len(selected_images)
            kept = sum(1 for i in selected_images if i["decision"] == "keep")
            rejected = sum(1 for i in selected_images if i["decision"] == "reject")
            bloopers = sum(1 for i in selected_images if i["decision"] == "blooper")
            candidates = sum(1 for i in selected_images if i["decision"] == "candidate")
            fixes = sum(1 for i in selected_images if i["decision"] == "fix")
            undecided = sum(1 for i in selected_images if image_is_undecided(i))
            warnings = [*self.warnings, *self.reference_warnings]
            if selected and selected_images:
                configured = {v["key"] for c in self.config.characters
                              if c["id"] == selected for v in c["variants"]}
                actual = {i["variant"] for i in selected_images}
                if configured and actual and not (configured & actual):
                    warnings.append(
                        "Variant IDs in the files do not match the configured variants. "
                        "Check the regex or add aliases in config.json."
                    )

            return {
                "app": APP_NAME,
                "version": APP_VERSION,
                "rev": self.rev,
                "scanning": self.scanning,
                "prefetching": self.prefetching,
                "generated_at": self.generated_at,
                "generated_at_iso": (datetime.fromtimestamp(self.generated_at, timezone.utc)
                                     .isoformat(timespec="seconds")) if self.generated_at else None,
                "title": self.config.title,
                "config_path": str(self.config.path),
                "data_dir": str(self.config.data_dir),
                "mask_export_dir": str(self.config.mask_export_dir),
                "selected": selected,
                "characters": characters,
                "selected_variants": (self._variant_defs(selected, {i["variant"] for i in selected_images})
                                      if selected else []),
                "references": references_payload,
                "fix_flags": self.fix_flag_defs,
                "poses": poses,
                "totals": {
                    "images": total,
                    "kept": kept,
                    "candidates": candidates,
                    "fixes": fixes,
                    "rejected": rejected,
                    "bloopers": bloopers,
                    "undecided": undecided,
                },
                "warnings": warnings,
                "sources": self.sources,
                "unmatched": self.unmatched,
                "unmatched_count": self.unmatched_count,
                "last_scan_error": self.last_scan_error,
            }

    def export(self, requested_character: str | None, fmt: str = "json") -> tuple[str, str]:
        snapshot = self.snapshot(requested_character)
        selected = snapshot["selected"]
        groups = []
        fix_items = []
        for pose in snapshot["poses"]:
            for variant in pose["variants"]:
                items = [a for a in variant["attempts"] if a["decision"] == "keep"]
                if items:
                    groups.append({
                        "pose": pose["id"],
                        "pose_label": pose["label"],
                        "variant": variant["id"],
                        "variant_label": variant["label"],
                        "images": [
                            {
                                "path": item["path"],
                                "name": item["name"],
                                "version": item["version"],
                                "version_label": item["version_label"],
                                "mask_categories": list(item.get("mask_categories") or []),
                            }
                            for item in items
                        ],
                    })
                for item in variant["attempts"]:
                    if item["decision"] == "fix":
                        fix_items.append({
                            "pose": pose["id"],
                            "pose_label": pose["label"],
                            "variant": variant["id"],
                            "variant_label": variant["label"],
                            "path": item["path"],
                            "name": item["name"],
                            "version_label": item["version_label"],
                            "mask_categories": list(item.get("mask_categories") or []),
                        })
        if fmt == "txt":
            lines = [item["path"] for group in groups for item in group["images"]]
            body = "\n".join(lines) + ("\n" if lines else "")
            return body, "text/plain; charset=utf-8"
        payload = {
            "app": APP_NAME,
            "exported_at": now_iso(),
            "character": selected,
            "count": sum(len(g["images"]) for g in groups),
            "groups": groups,
            "fix_count": len(fix_items),
            "fix": fix_items,
        }
        return json.dumps(payload, indent=2, ensure_ascii=False) + "\n", "application/json"

    def stop(self) -> None:
        self._stop.set()
        with self.lock:
            self._prefetch_token += 1


class PickerServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], handler: type[BaseHTTPRequestHandler],
                 library: Library):
        super().__init__(address, handler)
        self.library = library
        self.csrf_token = secrets.token_urlsafe(32)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = f"{APP_NAME}/{APP_VERSION}"
    timeout = REQUEST_TIMEOUT_SECONDS

    @property
    def library(self) -> Library:
        return self.server.library  # type: ignore[attr-defined]

    def _parse_host_header(self) -> tuple[str, int | None] | None:
        values = self.headers.get_all("Host") or []
        if len(values) != 1:
            return None
        raw = str(values[0] or "").strip()
        if not raw or any(char in raw for char in "/\\@"):
            return None
        try:
            parsed = urlsplit("//" + raw)
            hostname = parsed.hostname
            port = parsed.port
        except ValueError:
            return None
        if not hostname:
            return None
        return hostname.lower(), port

    def _host_allowed(self) -> bool:
        parsed = self._parse_host_header()
        if parsed is None:
            return False
        hostname, port = parsed
        actual_port = int(self.server.server_address[1])  # type: ignore[attr-defined]
        if port is None:
            port = 80
        return port == actual_port and is_loopback_host(hostname)

    def _origin_allowed(self) -> bool:
        origin = self.headers.get("Origin")
        if origin is None:
            return True
        if origin == "null":
            return False
        try:
            parsed = urlsplit(origin)
            port = parsed.port
        except ValueError:
            return False
        if parsed.scheme != "http" or parsed.username or parsed.password:
            return False
        if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
            return False
        if not parsed.hostname:
            return False
        actual_port = int(self.server.server_address[1])  # type: ignore[attr-defined]
        if port is None:
            port = 80
        return port == actual_port and is_loopback_host(parsed.hostname)

    def _require_host(self) -> bool:
        if self._host_allowed():
            return True
        self.close_connection = True
        self._error(HTTPStatus.FORBIDDEN, "invalid Host header")
        return False

    def log_message(self, fmt: str, *args: Any) -> None:
        # Image/thumbnail traffic is noisy; keep failures and startup visible.
        if "/api/image/" in self.path or "/api/skeleton/" in self.path or "/static/" in self.path:
            return
        super().log_message(fmt, *args)

    def handle_one_request(self) -> None:
        # Chromium routinely closes keep-alive sockets without a FIN handshake;
        # that is not a server error and should not print a traceback.
        try:
            super().handle_one_request()
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True

    # -- responses -------------------------------------------------------
    def _headers(self, status: int, content_type: str, length: int,
                 extra: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()

    def _json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._headers(status, "application/json; charset=utf-8", len(body),
                      {"Cache-Control": "no-store"})
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _error(self, status: int, message: str) -> None:
        self._json({"ok": False, "error": message}, status)

    def _send_file(self, path: Path, content_type: str, cache_control: str,
                   etag: str | None = None, content_disposition: str | None = None,
                   immutable: bool = False) -> None:
        try:
            stat = path.stat()
        except OSError:
            self._error(HTTPStatus.NOT_FOUND, "file not found")
            return
        if etag is None:
            etag = f'"{path.name}-{stat.st_mtime_ns}-{stat.st_size}"'
        if self.headers.get("If-None-Match") == etag:
            self.send_response(HTTPStatus.NOT_MODIFIED)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", cache_control)
            self.end_headers()
            return
        extra = {
            "ETag": etag,
            "Cache-Control": cache_control,
            "Last-Modified": self.date_time_string(stat.st_mtime),
            "Accept-Ranges": "none",
        }
        if content_disposition:
            extra["Content-Disposition"] = content_disposition
        self._headers(HTTPStatus.OK, content_type, stat.st_size, extra)
        try:
            with path.open("rb") as handle:
                while True:
                    chunk = handle.read(1024 * 256)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    # -- GET -------------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802
        if not self._require_host():
            return
        parsed = urlsplit(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        try:
            if path == "/api/health":
                image_count = len(self.library.images)
                self._json({
                    "ok": True,
                    "app": APP_NAME,
                    "version": APP_VERSION,
                    "pid": os.getpid(),
                    "rev": self.library.rev,
                    "scanning": self.library.scanning,
                    "images": image_count,
                    "config_path": str(self.library.config.path),
                    "csrf_header": CSRF_HEADER,
                    "csrf_token": self.server.csrf_token,  # type: ignore[attr-defined]
                })
                return
            if path == "/api/library":
                character = (query.get("character") or [None])[0]
                self._json(self.library.snapshot(character))
                return
            match = re.fullmatch(r"/api/mask/([0-9a-f]{12,40})", path)
            if match:
                image_id = match.group(1)
                try:
                    strokes = self.library.mask_strokes_for(image_id)
                except KeyError:
                    self._error(HTTPStatus.NOT_FOUND, "unknown image")
                    return
                self._json({"ok": True, "id": image_id, "strokes": strokes})
                return
            if path == "/api/export":
                character = (query.get("character") or [None])[0]
                fmt = (query.get("format") or ["json"])[0].lower()
                if fmt not in ("json", "txt"):
                    self._error(HTTPStatus.BAD_REQUEST, "format must be json or txt")
                    return
                body, content_type = self.library.export(character, fmt)
                snapshot = self.library.snapshot(character)
                safe_char = re.sub(r"[^A-Za-z0-9._-]+", "-",
                                   snapshot.get("selected") or "all")
                suffix = "json" if fmt == "json" else "txt"
                data = body.encode("utf-8")
                self._headers(
                    HTTPStatus.OK, content_type, len(data),
                    {
                        "Content-Disposition": f'attachment; filename="lora-picker-{safe_char}-accepted.{suffix}"',
                        "Cache-Control": "no-store",
                    },
                )
                self.wfile.write(data)
                return
            match = re.fullmatch(r"/api/image/([0-9a-f]{12,40})", path)
            if match:
                self._serve_image(match.group(1), query)
                return
            match = re.fullmatch(r"/api/reference/([0-9a-f]{12,40})", path)
            if match:
                self._serve_reference(match.group(1))
                return
            match = re.fullmatch(r"/api/skeleton/([^/]+)", path)
            if match:
                character = (query.get("character") or [None])[0]
                self._serve_skeleton(unquote(match.group(1)), character)
                return
            if path in ("/", "/index.html"):
                self._serve_static(BASE_DIR / "static" / "index.html",
                                   content_type="text/html; charset=utf-8",
                                   security_headers=True)
                return
            if path == "/favicon.ico":
                self._serve_static(BASE_DIR / "static" / "icon.svg",
                                   content_type="image/svg+xml")
                return
            if path.startswith("/static/"):
                relative = unquote(path[len("/static/"):])
                candidate = (BASE_DIR / "static" / relative).resolve()
                static_root = (BASE_DIR / "static").resolve()
                if not candidate.is_relative_to(static_root):
                    self._error(HTTPStatus.NOT_FOUND, "not found")
                    return
                content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
                if candidate.suffix == ".js":
                    content_type = "text/javascript; charset=utf-8"
                elif candidate.suffix == ".css":
                    content_type = "text/css; charset=utf-8"
                self._serve_static(candidate, content_type=content_type)
                return
            self._error(HTTPStatus.NOT_FOUND, "not found")
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            try:
                self._error(HTTPStatus.INTERNAL_SERVER_ERROR, str(exc))
            except Exception:  # noqa: BLE001
                pass

    def _serve_static(self, path: Path, content_type: str,
                      security_headers: bool = False) -> None:
        if not path.is_file():
            self._error(HTTPStatus.NOT_FOUND, "not found")
            return
        data = path.read_bytes()
        extra = {"Cache-Control": "no-cache"}
        if security_headers:
            extra["Content-Security-Policy"] = (
                "default-src 'self'; img-src 'self' data:; style-src 'self'; "
                "script-src 'self'; connect-src 'self'; font-src 'self'; "
                "frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
            )
        self._headers(HTTPStatus.OK, content_type, len(data), extra)
        self.wfile.write(data)

    def _serve_image(self, image_id: str, query: dict[str, list[str]]) -> None:
        with self.library.lock:
            image = self.library.images.get(image_id)
            image = dict(image) if image else None
        if not image:
            self._error(HTTPStatus.NOT_FOUND, "unknown image")
            return
        size = (query.get("size") or ["full"])[0].lower()
        if size == "thumb":
            thumb = self.library.thumb_cache.ensure(image)
            if thumb:
                self._send_file(
                    thumb,
                    "image/webp",
                    "private, max-age=31536000, immutable",
                    etag=f'"{image_id}-{image["mtime_ns"]}-thumb-{self.library.thumb_cache.size}"',
                )
                return
        path = Path(image["path"])
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        self._send_file(
            path,
            content_type,
            "private, max-age=300",
            etag=f'"{image_id}-{image["mtime_ns"]}-{size}"',
        )

    def _serve_reference(self, ref_id: str) -> None:
        with self.library.lock:
            path = self.library.reference_files.get(ref_id)
        if not path:
            self._error(HTTPStatus.NOT_FOUND, "unknown reference")
            return
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        try:
            mtime = path.stat().st_mtime_ns
        except OSError:
            self._error(HTTPStatus.NOT_FOUND, "reference file missing")
            return
        self._send_file(
            path,
            content_type,
            "private, max-age=86400",
            etag=f'"{ref_id}-{mtime}"',
        )

    def _serve_skeleton(self, pose_key: str, character: str | None = None) -> None:
        key = norm_key(pose_key)
        path = self.library.pose_skeleton(character, key)
        if path:
            content_type = mimetypes.guess_type(path.name)[0] or "image/svg+xml"
            self._send_file(
                path,
                content_type,
                "private, max-age=86400",
                etag=f'"{path.name}-{path.stat().st_mtime_ns}"',
            )
            return
        label = self.library.pose_label(character, key)
        svg = skeleton_svg(key or "0", label)
        data = svg.encode("utf-8")
        etag = f'"{hashlib.sha1(data).hexdigest()[:16]}"'
        if self.headers.get("If-None-Match") == etag:
            self.send_response(HTTPStatus.NOT_MODIFIED)
            self.send_header("ETag", etag)
            self.end_headers()
            return
        self._headers(
            HTTPStatus.OK, "image/svg+xml; charset=utf-8", len(data),
            {"ETag": etag, "Cache-Control": "private, max-age=86400"},
        )
        self.wfile.write(data)

    # -- POST ------------------------------------------------------------
    def do_POST(self) -> None:  # noqa: N802
        if not self._require_host():
            return
        if not self._origin_allowed():
            self.close_connection = True
            self._error(HTTPStatus.FORBIDDEN, "foreign Origin")
            return
        content_type = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            self.close_connection = True
            self._error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Content-Type must be application/json")
            return
        token = self.headers.get(CSRF_HEADER) or ""
        expected_token = str(self.server.csrf_token)  # type: ignore[attr-defined]
        if not secrets.compare_digest(token, expected_token):
            self.close_connection = True
            self._error(HTTPStatus.FORBIDDEN, f"missing or invalid {CSRF_HEADER} header")
            return
        if self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            self._error(HTTPStatus.BAD_REQUEST, "Transfer-Encoding is not supported")
            return
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            length = 0
        else:
            try:
                length = int(raw_length)
            except (TypeError, ValueError):
                self.close_connection = True
                self._error(HTTPStatus.BAD_REQUEST, "invalid Content-Length")
                return
        if length < 0:
            self.close_connection = True
            self._error(HTTPStatus.BAD_REQUEST, "invalid Content-Length")
            return
        if length > MAX_POST_BYTES:
            self.close_connection = True
            self._error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "request too large")
            return
        try:
            raw = self.rfile.read(length) if length else b""
        except TimeoutError:
            self.close_connection = True
            self._error(HTTPStatus.REQUEST_TIMEOUT, "request timeout")
            return
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
            return
        if len(raw) != length:
            self.close_connection = True
            self._error(HTTPStatus.BAD_REQUEST, "incomplete request body")
            return
        parsed = urlsplit(self.path)
        try:
            if parsed.path == "/api/decision":
                payload = json.loads(raw or b"{}")
                image_id = str(payload.get("id") or "")
                if not re.fullmatch(r"[0-9a-f]{12,40}", image_id):
                    self._error(HTTPStatus.BAD_REQUEST, "bad image id")
                    return
                decision = payload.get("decision")
                if decision is not None:
                    decision = str(decision).lower()
                updated = self.library.set_decision(image_id, decision)
                self._json({
                    "ok": True,
                    "id": image_id,
                    "decision": updated["decision"],
                    "rev": self.library.rev,
                })
                return
            if parsed.path == "/api/mask":
                payload = json.loads(raw or b"{}")
                image_id = str(payload.get("id") or "")
                if not re.fullmatch(r"[0-9a-f]{12,40}", image_id):
                    self._error(HTTPStatus.BAD_REQUEST, "bad image id")
                    return
                strokes = payload.get("strokes", [])
                updated = self.library.save_mask(image_id, strokes)
                updated["ok"] = True
                updated["rev"] = self.library.rev
                self._json(updated)
                return
            if parsed.path == "/api/move":
                payload = json.loads(raw or b"{}")
                image_id = str(payload.get("id") or "")
                if not re.fullmatch(r"[0-9a-f]{12,40}", image_id):
                    self._error(HTTPStatus.BAD_REQUEST, "bad image id")
                    return
                if payload.get("clear") is True:
                    updated = self.library.clear_placement(image_id)
                else:
                    pose = str(payload.get("pose") or "").strip()
                    variant = str(payload.get("variant") or "").strip()
                    if not pose or not variant:
                        self._error(HTTPStatus.BAD_REQUEST, "pose and variant are required")
                        return
                    updated = self.library.move_placement(image_id, pose, variant)
                updated["ok"] = True
                updated["rev"] = self.library.rev
                self._json(updated)
                return
            if parsed.path == "/api/refresh":
                if self.library.config_changed():
                    error = self.library.reload_config()
                    if error:
                        self._error(HTTPStatus.BAD_REQUEST, f"config reload failed: {error}")
                        return
                started = self.library.start_scan()
                self._json({"ok": True, "started": started,
                            "scanning": self.library.scanning})
                return
            self._error(HTTPStatus.NOT_FOUND, "not found")
        except json.JSONDecodeError:
            self._error(HTTPStatus.BAD_REQUEST, "body must be JSON")
        except KeyError:
            self._error(HTTPStatus.NOT_FOUND, "unknown image")
        except (ValueError, RuntimeError) as exc:
            self._error(HTTPStatus.BAD_REQUEST, str(exc))
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            try:
                self._error(HTTPStatus.INTERNAL_SERVER_ERROR, str(exc))
            except Exception:  # noqa: BLE001
                pass


class NonLoopbackHostError(ValueError):
    """Raised when the server would be exposed beyond loopback."""

    def __init__(self, host: str):
        super().__init__(
            f"refusing to bind non-loopback host {host!r}; this app is local-only"
        )


class ServerRuntime:
    """Own the HTTP server and library worker for browser or desktop use."""

    def __init__(self, config: Config):
        self.config = config
        self.library: Library | None = None
        self.server: PickerServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        if self.server is None:
            raise RuntimeError("server has not been started")
        host, port = self.server.server_address[:2]
        host_text = str(host)
        if ":" in host_text and not host_text.startswith("["):
            host_text = f"[{host_text}]"
        return f"http://{host_text}:{port}/"

    def start(self) -> None:
        if self.server is not None:
            return
        if not is_loopback_host(self.config.host):
            raise NonLoopbackHostError(self.config.host)

        library = Library(self.config, autostart=False)
        try:
            server = PickerServer((self.config.host, self.config.port), Handler, library)
        except OSError:
            library.stop()
            raise

        thread = threading.Thread(
            target=server.serve_forever,
            kwargs={"poll_interval": 0.4},
            name="lora-server",
            daemon=True,
        )
        try:
            thread.start()
        except Exception:
            server.server_close()
            library.stop()
            raise

        self.library = library
        self.server = server
        self._thread = thread
        library.start_scan()

    def wait(self) -> None:
        if self._thread is not None:
            self._thread.join()

    def stop(self) -> None:
        server = self.server
        thread = self._thread
        library = self.library
        self.server = None
        self._thread = None
        self.library = None
        if server is not None:
            server.shutdown()
            if thread is not None:
                thread.join(timeout=5.0)
            server.server_close()
        if library is not None:
            library.stop()


def print_scan(config: Config) -> int:
    library = Library(config, autostart=False)
    library.scan_now()
    snapshot = library.snapshot(None)
    images = []
    with library.lock:
        for image in sorted(library.images.values(),
                            key=lambda i: (natural_key(i["character"]),
                                           natural_key(i["pose"]),
                                           natural_key(i["variant"]),
                                           i.get("version_num") if i.get("version_num") is not None else 0,
                                           i["mtime"])):
            images.append({
                "path": image["path"],
                "character": image["character"],
                "pose": image["pose"],
                "variant": image["variant"],
                "version": image["version"],
                "version_label": version_label(image["version"], 0),
                "decision": image["decision"],
                "mask_categories": image.get("mask_categories", []),
                "masked": bool(image.get("masked")),
                "source": image["source"],
            })
    payload = {
        "config": str(config.path),
        "mask_export_dir": str(config.mask_export_dir),
        "images": len(images),
        "characters": snapshot["characters"],
        "fix_flags": snapshot.get("fix_flags", []),
        "poses": snapshot["poses"],
        "warnings": snapshot["warnings"],
        "sources": snapshot["sources"],
        "unmatched": snapshot["unmatched"],
        "unmatched_count": snapshot["unmatched_count"],
        "mapped": images,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="LoRA Picker")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG),
                        help="path to config.json (default: next to app.py)")
    parser.add_argument("--host", help="override bind address (loopback only; default: 127.0.0.1)")
    parser.add_argument("--port", type=int, help="override port (default: config or 38110)")
    parser.add_argument("--scan", action="store_true",
                        help="scan, print the mapping as JSON, and exit")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {APP_VERSION}")
    args = parser.parse_args(argv)

    config = load_config(args.config)
    if args.host:
        config.host = args.host
    if args.port:
        config.port = args.port

    if args.scan:
        return print_scan(config)

    runtime = ServerRuntime(config)
    try:
        runtime.start()
    except NonLoopbackHostError as exc:
        print(f"lora-picker: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"lora-picker: cannot bind {config.host}:{config.port}: {exc}", file=sys.stderr)
        return 1

    def on_signal(signum: int, frame: Any) -> None:
        server = runtime.server
        if server is not None:
            threading.Thread(target=server.shutdown, name="lora-shutdown", daemon=True).start()

    signal.signal(signal.SIGINT, on_signal)
    signal.signal(signal.SIGTERM, on_signal)

    print(f"{APP_NAME} {APP_VERSION}: {runtime.url}", flush=True)
    print(f"config: {config.path}", flush=True)
    try:
        runtime.wait()
    finally:
        runtime.stop()
        print("lora-picker: stopped", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Open LoRA Picker in a native desktop window.

The existing loopback server runs in a background thread. pywebview supplies
the operating system's webview, so no browser window or Node.js runtime is
needed. The browser entry point in app.py remains available.

Run:
    python3 desktop.py
    python3 desktop.py --config path/to/config.json
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

from app import (
    APP_NAME,
    APP_VERSION,
    DEFAULT_CONFIG,
    NonLoopbackHostError,
    ServerRuntime,
    load_config,
)

BASE_DIR = Path(__file__).resolve().parent
WINDOW_WIDTH = 1440
WINDOW_HEIGHT = 900
WINDOW_MIN_SIZE = (900, 600)
WINDOW_BACKGROUND = "#0f1218"


def default_storage_path() -> Path:
    """Return the per-user directory for the persistent webview profile."""
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "lora-picker" / "webview"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "lora-picker" / "webview"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "lora-picker" / "webview"


def window_icon() -> Path | None:
    icon = BASE_DIR / "static" / ("icon.ico" if sys.platform == "win32" else "icon.png")
    return icon if icon.is_file() else None


def _load_webview() -> Any | None:
    try:
        import webview
    except ImportError:
        print(
            "lora-picker: the desktop window requires the optional pywebview package.\n"
            "Install it with: python3 -m pip install -r requirements-desktop.txt\n"
            "The browser version remains available with: python3 app.py",
            file=sys.stderr,
        )
        return None
    return webview


def _prepare_storage(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True, mode=0o700)
    except OSError as exc:
        print(f"lora-picker: cannot create the desktop storage directory {path}: {exc}",
              file=sys.stderr)
        return False
    if not os.access(path, os.W_OK):
        print(f"lora-picker: desktop storage directory is not writable: {path}",
              file=sys.stderr)
        return False
    return True


def run_desktop(
    config: Any,
    *,
    webview_module: Any | None = None,
    storage_path: Path | None = None,
) -> int:
    webview = webview_module if webview_module is not None else _load_webview()
    if webview is None:
        return 1
    if int(config.port) <= 0:
        print(
            "lora-picker: desktop mode needs a fixed loopback port; "
            "set 'port' in config.json to a value greater than 0",
            file=sys.stderr,
        )
        return 2

    profile = (storage_path if storage_path is not None else default_storage_path())
    profile = profile.expanduser().resolve()
    if not _prepare_storage(profile):
        return 1

    runtime = ServerRuntime(config)
    try:
        runtime.start()
    except NonLoopbackHostError as exc:
        print(f"lora-picker: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"lora-picker: cannot bind {config.host}:{config.port}: {exc}", file=sys.stderr)
        return 1

    status = 0
    try:
        print(f"{APP_NAME} {APP_VERSION}: opening desktop window at {runtime.url}", flush=True)
        print(f"config: {config.path}", flush=True)
        print(f"desktop storage: {profile}", flush=True)

        webview.settings["ALLOW_DOWNLOADS"] = True
        # This window only needs the loopback app. Do not open a browser for
        # new-window links or enable local file URLs that the app does not use.
        webview.settings["ALLOW_FILE_URLS"] = False
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = False
        icon = window_icon()
        window = webview.create_window(
            config.title,
            runtime.url,
            width=WINDOW_WIDTH,
            height=WINDOW_HEIGHT,
            min_size=WINDOW_MIN_SIZE,
            background_color=WINDOW_BACKGROUND,
            text_select=True,
            zoomable=True,
        )
        if window is None:
            print("lora-picker: pywebview could not create the desktop window",
                  file=sys.stderr)
            status = 1
            return status

        start_options: dict[str, Any] = {
            "debug": False,
            "private_mode": False,
            "storage_path": str(profile),
        }
        if sys.platform.startswith("linux"):
            # Linux desktop support in this project is documented around
            # WebKitGTK, not a separately installed Qt runtime.
            start_options["gui"] = "gtk"
        if icon is not None:
            start_options["icon"] = str(icon)
        webview.start(**start_options)
    except KeyboardInterrupt:
        print("lora-picker: desktop window interrupted", file=sys.stderr)
    except webview.WebViewException as exc:
        print(
            f"lora-picker: cannot start the desktop window: {exc}\n"
            "See the Desktop window section of README.md for platform requirements.",
            file=sys.stderr,
        )
        status = 1
    finally:
        runtime.stop()
        print("lora-picker: stopped", flush=True)
    return status


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="LoRA Picker desktop window")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG),
                        help="path to config.json (default: next to desktop.py)")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {APP_VERSION}")
    args = parser.parse_args(argv)
    return run_desktop(load_config(args.config))


if __name__ == "__main__":
    raise SystemExit(main())

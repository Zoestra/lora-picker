#!/usr/bin/env python3
"""Headless tests for the desktop launcher and its server lifecycle."""
from __future__ import annotations

import contextlib
import io
import json
import socket
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app as picker  # noqa: E402
import desktop  # noqa: E402


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def write_config(base: Path, port: int, **overrides: Any) -> Path:
    config = {
        "title": "desktop test",
        "host": "127.0.0.1",
        "port": port,
        "default_character": "character-a",
        "characters": [
            {
                "id": "character-a",
                "label": "Character A",
                "variants": [{"id": "1", "label": "Variant A"}],
                "poses": [{"id": "01", "label": "Pose 01"}],
            }
        ],
        "sources": [],
        "data_dir": "data",
        "cache_dir": "cache/thumbs",
        "mask_export_dir": "masks",
    }
    config.update(overrides)
    path = base / "config.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


class FakeWindow:
    pass


class FakeWebView:
    WebViewException = type("FakeWebViewException", (Exception,), {})

    def __init__(self, *, on_start: Callable[[str], None] | None = None):
        self.settings: dict[str, Any] = {}
        self.windows: list[dict[str, Any]] = []
        self.start_options: dict[str, Any] = {}
        self.started = False
        self._on_start = on_start

    def create_window(self, *args: Any, **kwargs: Any) -> FakeWindow:
        self.windows.append({"args": args, "kwargs": kwargs})
        return FakeWindow()

    def start(self, **options: Any) -> None:
        self.started = True
        self.start_options = options
        if self._on_start is not None:
            self._on_start(self.windows[0]["args"][1])


def connection_refused(port: int) -> bool:
    with socket.socket() as sock:
        sock.settimeout(1)
        return sock.connect_ex(("127.0.0.1", port)) != 0


def run_desktop(config_path: Path, fake: FakeWebView, profile: Path) -> int:
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return desktop.run_desktop(
            picker.load_config(config_path),
            webview_module=fake,
            storage_path=profile,
        )


def test_window_lifecycle() -> None:
    port = free_port()
    with tempfile.TemporaryDirectory(prefix="lora-picker-desktop-") as tmp:
        base = Path(tmp)
        config_path = write_config(base, port)
        profile = base / "profile"
        health: list[dict[str, Any]] = []

        def on_start(url: str) -> None:
            with urllib.request.urlopen(f"{url}api/health", timeout=5) as response:
                health.append(json.loads(response.read()))

        fake = FakeWebView(on_start=on_start)
        result = run_desktop(config_path, fake, profile)

        assert result == 0, result
        assert fake.started
        assert fake.windows, "desktop window was not created"
        window = fake.windows[0]
        assert window["args"] == ("desktop test", f"http://127.0.0.1:{port}/")
        assert window["kwargs"]["min_size"] == desktop.WINDOW_MIN_SIZE
        assert window["kwargs"]["text_select"] is True
        assert window["kwargs"]["zoomable"] is True
        assert fake.settings["ALLOW_DOWNLOADS"] is True
        assert fake.settings["ALLOW_FILE_URLS"] is False
        assert fake.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] is False
        assert fake.start_options["private_mode"] is False
        assert fake.start_options["storage_path"] == str(profile)
        assert fake.start_options["debug"] is False
        if sys.platform.startswith("linux"):
            assert fake.start_options["gui"] == "gtk"
        assert health and health[0]["ok"] is True
        assert profile.is_dir()
        assert connection_refused(port), "server still listening after window closed"

        # A second launch must stop cleanly as well, even after the first close.
        fake2 = FakeWebView()
        result = run_desktop(config_path, fake2, profile)
        assert result == 0, result
        assert connection_refused(port), "server still listening after second close"


def test_startup_failures_clean_up() -> None:
    occupied = socket.socket()
    occupied.bind(("127.0.0.1", 0))
    occupied.listen(1)
    port = int(occupied.getsockname()[1])
    try:
        with tempfile.TemporaryDirectory(prefix="lora-picker-desktop-") as tmp:
            base = Path(tmp)
            config_path = write_config(base, port)
            fake = FakeWebView()
            result = run_desktop(config_path, fake, base / "profile")
            assert result == 1, result
            assert not fake.windows, "a window should not open when binding fails"
    finally:
        occupied.close()

    with tempfile.TemporaryDirectory(prefix="lora-picker-desktop-") as tmp:
        base = Path(tmp)
        config_path = write_config(base, free_port(), host="0.0.0.0")
        fake = FakeWebView()
        result = run_desktop(config_path, fake, base / "profile")
        assert result == 2, result
        assert not fake.windows, "a window should not open for a non-loopback host"

    with tempfile.TemporaryDirectory(prefix="lora-picker-desktop-") as tmp:
        base = Path(tmp)
        config_path = write_config(base, 0)
        fake = FakeWebView()
        result = run_desktop(config_path, fake, base / "profile")
        assert result == 2, result
        assert not fake.windows, "a window should not open with an automatic port"


def test_window_start_failure_stops_server() -> None:
    port = free_port()
    with tempfile.TemporaryDirectory(prefix="lora-picker-desktop-") as tmp:
        base = Path(tmp)
        config_path = write_config(base, port)
        fake = FakeWebView()

        def fail_start(**_options: Any) -> None:
            raise FakeWebView.WebViewException("no webview backend")

        fake.start = fail_start  # type: ignore[method-assign]
        result = run_desktop(config_path, fake, base / "profile")
        assert result == 1, result
        assert connection_refused(port), "server still listening after a startup error"


def main() -> int:
    test_window_lifecycle()
    test_startup_failures_clean_up()
    test_window_start_failure_stops_server()
    print("desktop tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

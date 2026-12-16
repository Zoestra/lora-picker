# LoRA Picker

A local, read-only review board for LoRA generation runs. Poses are rows,
variants are leaves, and every attempt for a pose/variant is a horizontally
scrolling strip. Mark shots accepted, candidate, fix, blooper, or rejected;
add master references; paint repair masks; export the accepted set.

The picker never moves or modifies source images. Decisions, placements, and
mask strokes live in a local SQLite database, and mask exports go to a
separate folder.

Status: development version. It can run in a native desktop window or as a
local Python web app. An in-app setup wizard and packaged installers are
planned.

## Requirements

- Python 3.10+
- Pillow
- No Node.js or frontend build step
- For the desktop window: pywebview and the operating system's webview

## Quick start

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install Pillow
cp config.example.json config.json
# edit config.json: source roots, characters, variants, and poses
python3 app.py
# http://127.0.0.1:38110/
```

These shell examples use POSIX syntax. On fish, source
`.venv/bin/activate.fish`; on Windows, use `.venv\Scripts\activate`. You can
also skip activation and call the environment's interpreter directly, for
example `.venv/bin/python desktop.py`.

`config.example.json` is a template only. `config.json` is the real
configuration and the picker refuses to start without it. The source root in
the example is an intentional placeholder.

Use another configuration file with:

```bash
python3 app.py --config path/to/config.json
python3 app.py --scan          # print the current mapping as JSON and exit
```

The server binds to loopback by default and refuses non-loopback bind
addresses. `--host` and `--port` are available for local development.

## Desktop window

The desktop window wraps the same local server in
[pywebview](https://pywebview.flowrl.com/) and uses the operating system's
webview. It has no browser tabs or address bar and does not start a browser.
The browser entry point and `--scan` remain available.

Install the optional desktop dependencies and launch:

```bash
python3 -m pip install -r requirements-desktop.txt
python3 desktop.py
python3 desktop.py --config path/to/config.json
```

The launcher uses the configured loopback `host` and `port` rather than a
random port; port `0` (automatic port selection) is not accepted in desktop
mode. Keeping the origin stable lets UI preferences such as the theme, filter,
density, and selected character survive restarts. If the port is already in
use, close the other instance or choose a different loopback port in
`config.json`.

Desktop mode has its own persistent per-user webview profile, so its UI
preferences are separate from browser mode. Decisions, placements, and mask
strokes still use the configured data directory and database, so both modes see
the same review data. Accepted exports use the webview's native save dialog;
repair masks still write to `mask_export_dir`.

Platform requirements:

- **Windows:** the WebView2 Runtime must be available. It is normally installed
  with Edge on Windows 10 and 11.
- **Linux:** pywebview needs PyGObject, GTK 3, and WebKitGTK from the system, not
  just the Python package. Package names vary by distribution (for example,
  `python3-gi`, `gir1.2-gtk-3.0`, and the WebKitGTK 4.1 typelib on recent
  Debian/Ubuntu). A normal virtual environment cannot see those system
  packages, so create it with `--system-site-packages`, or install PyGObject and
  its build dependencies into the environment.
- **macOS:** uses the built-in WKWebView. Support remains best-effort and
  unsigned.

Packaged installers are not built yet; use a checkout and virtual environment.

## Themes

The **THEME** picker in the top bar switches between the default dark palette,
the light palette, and the contributed dark palette. The choice is remembered
in the browser profile, or in the desktop webview profile when using
`desktop.py`; dark is used when no choice has been saved. Theme choice is a UI
preference, not part of `config.json` or the decision database.

## Data model

```text
character  (Character A, Character B, ...)
  └─ pose  (01 … 15; the skeleton column)
       └─ variant  (one leaf per configured variant)
            └─ attempt  (one image; sorted by version, then mtime)
```

A filename such as `character-a_pose01_v2_0007.png` is parsed as character
`character-a`, pose `01`, variant `2`, and version `0007` by the built-in
pattern. Character, pose, and variant values are matched against configured
aliases. A file without a character token falls back to `default_character`.

## Configuration

Everything about discovery is in JSON, so the configuration can be edited by
hand or by a script. Start from [`config.example.json`](config.example.json).

Top-level keys:

| key | meaning |
|---|---|
| `title` | Window/application title. |
| `host` | Bind address. Must be a loopback address; defaults to `127.0.0.1`. |
| `port` | Bind port; defaults to `38110`. |
| `thumbnail_size` | Longest thumbnail edge in pixels. |
| `thumbnail_quality` | WebP quality, 30–95. |
| `max_files` | Upper bound on files indexed per scan. |
| `default_character` | Character used when a filename has no character token. |
| `characters` | Character definitions, including variants, poses, and references. |
| `poses` | Optional shared fallback poses for characters that omit their own. |
| `sources` | Image folders to scan. |
| `manifest` | Optional explicit image manifest; defaults to `manifest.json`. |
| `fix_flags` | Repair-mask categories and their shortcut keys/colors. |
| `data_dir` | Decisions database directory; relative to the config file. |
| `cache_dir` | Thumbnail cache directory; relative to the config file. |
| `mask_export_dir` | Mask export directory; relative to the config file. |

### Characters, variants, and poses

Characters are configured as a list. Each character can define its own
variants, poses, and master references:

```json
{
  "id": "character-a",
  "label": "Character A",
  "aliases": ["char-a"],
  "variants": [
    { "id": "1", "label": "Streetwear", "aliases": ["a"] }
  ],
  "poses": [
    {
      "id": "01",
      "label": "Standing front",
      "skeleton": "skeletons/pose-01.svg"
    }
  ],
  "references": [
    { "path": "references/front.png", "label": "Front", "variants": ["1"] }
  ]
}
```

If a character omits `poses`, the top-level `poses` list is used as a shared
fallback. Pose IDs are scoped to the character, so two characters can use the
same ID with different labels or skeletons.

### Sources

Each source is one folder tree. Images can live in unrelated folders.

```json
{
  "label": "LoRA prep output",
  "root": "~/Pictures/lora-prep",
  "target": "path",
  "pattern": "(?i)(?:(?P<character>[^/]+?)[ /_-]+)?pose[ _-]?(?P<pose>\\d{1,3})(?:[ _-]+v(?:ar(?:iant)?)?[ _-]?(?P<variant>[a-z0-9]+))?(?:[ _-]+(?P<version>\\d+))?[^/]*\\.(?:png|jpe?g|webp|gif|bmp|tiff?)$",
  "exclude": ["**/tmp/**", "**/*.tmp", "**/*.part"]
}
```

| key | meaning |
|---|---|
| `root` | Folder to walk. `~` and environment variables are expanded. |
| `label` | Name shown in warnings and diagnostics. |
| `target` | `path` (default) applies the regex to the relative path; `filename` applies it to the basename only. |
| `pattern` | Python regex with named groups `character`, `pose`, `variant`, `version` (aliases `char`, `var`, `ver`, and `attempt` also work). |
| `character`, `pose`, `variant`, `version` | Optional constants used when the regex omits a group. |
| `extensions` | Optional list; defaults to png, jpg, jpeg, webp, gif, bmp, tif, tiff. |
| `exclude` | Optional glob list applied to the relative path. |

If `pattern` is omitted, the built-in `character_pose01_v1_0007.png` convention
is used. File symlinks in a source root are skipped if they resolve outside
that source root. Directory symlinks are not followed.

### Manifest

A manifest is explicit input for libraries whose filenames are not systematic:

```json
{
  "images": [
    {
      "path": "images/example.png",
      "character": "character-a",
      "pose": "01",
      "variant": "1",
      "version": "0001"
    }
  ]
}
```

Paths can be absolute or relative to the manifest. `character` may be omitted
when `default_character` is set; `version` may also be written as `attempt`.
Manifest entries are explicit configuration, so they may point outside the
configured source roots.

### Master references

References are read-only images shown in the reference drawer. Configure them
per character with `references` or top-level `references`. A reference can be
bound to one or more variants with `variant` or `variants` (IDs or aliases).
When none are configured, the app also looks for images under the config
directory and source roots in these folders:

```text
references/<character>/  references/
reference/<character>/   reference/
refs/<character>/        refs/
master-reference/<character>/  master-reference/
```

### Fix categories

`fix_flags` defines the repair-mask categories. Each entry has an `id`, a
`label`, and a shortcut `key`; `color` and `aliases` are optional. The starting
example uses generic categories: bad face, bad hands, and skintone. Shortcut
keys are single characters and must not collide with the picker's own keys.

Categories are represented by painted mask layers, not by a separate tag on
the image. The mask editor stores strokes per image and exports per-category
masks plus a combined mask and masked image under `mask_export_dir`.

## Decisions and export

Decisions live in `data/decisions.db` (SQLite). They are keyed by the image
path, so moving a source file loses its decision. The picker never deletes
source images.

- **Accept** (`A`, green) — final selection.
- **Candidate** (`C`, purple) — shortlist for a later round.
- **Fix** (`F`, orange) — needs repair; mask layers supply its categories.
- **Blooper** (`B`, yellow).
- **Reject** (`R`, red).
- **Clear** (`X`) — back to undecided.

Decisions, mask strokes, and placements are available through the local API
and can be exported. `EXPORT ACCEPTED` downloads JSON grouped by pose and
variant, with absolute paths and mask categories. `GET /api/export` also
supports `format=txt` for one accepted path per line.

## Local API and security

The server is local-only by design:

- It refuses to bind to a non-loopback `host` or `--host` value.
- Requests must carry a loopback `Host` header with the correct port.
- Cross-origin `Origin` headers on POST requests are rejected.
- POST bodies must use `Content-Type: application/json` and include an
  `X-Picker-Token` CSRF header. Fetch the token from `GET /api/health`; it is
  generated fresh per server process.
- Request bodies are capped at 8 MiB, and request reads have a 15-second
  socket timeout.
- File symlinks that resolve outside a configured source root are skipped.

The API has no authentication for other processes on the same machine; do not
expose the loopback port to a network. Endpoints:

```text
GET  /api/health
GET  /api/library?character=<id>
GET  /api/mask/<image-id>
GET  /api/export?character=<id>&format=json|txt
GET  /api/image/<image-id>?size=thumb|full
GET  /api/reference/<reference-id>
GET  /api/skeleton/<pose-key>?character=<id>
POST /api/decision
POST /api/mask
POST /api/move
POST /api/refresh
```

JSON POST example:

```bash
TOKEN=$(curl -s http://127.0.0.1:38110/api/health | python3 -c 'import json,sys; print(json.load(sys.stdin)["csrf_token"])')
curl -s -H 'Content-Type: application/json' \
  -H "X-Picker-Token: $TOKEN" \
  -d '{"id":"<image-id>","decision":"keep"}' \
  http://127.0.0.1:38110/api/decision
```

## Development

`dev/` is a fully synthetic sandbox with 280 generated images, two demo
references, its own database, cache, and mask export folder. Use it for UI
work and manual testing; never point development tools at a real library. See
[`dev/README.md`](dev/README.md).

```bash
python3 tools/make_sandbox.py
python3 app.py --config dev/config.json
# http://127.0.0.1:38120/

python3 desktop.py --config dev/config.json
# native window using the same sandbox and port
```

Only one of the browser and desktop instances can use the sandbox port at a
time.

End-to-end coverage is a self-contained Python smoke test:

```bash
python3 tests/smoke_test.py
```

The smoke test builds its own temporary library, starts the server, exercises
scanning, decisions, masks, moves, exports, config reload, and the security
guards, then cleans up.

The desktop lifecycle is covered separately with a fake webview, so it needs no
display:

```bash
python3 tests/desktop_test.py
```

It checks window settings, clean shutdown, bind failures, and loopback
enforcement.

## License

LoRA Picker is licensed under the GNU General Public License, version 3 or
later (GPL-3.0-or-later). See [`LICENSE`](LICENSE).

Copyright (C) 2026 Zoestra.

This program is free software: you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License, or (at your option) any later
version.

This program is distributed in the hope that it will be useful, but WITHOUT
ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
FOR A PARTICULAR PURPOSE. See the GNU General Public License for more details.

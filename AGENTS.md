# LoRA Picker — agent and contributor notes

LoRA Picker is a local, read-only review board for LoRA generation runs. It is a
Python application with a static HTML/CSS/JS frontend. Keep it Node-free: no
npm, bundler, or Electron.

## Operating and automating

- Run with `python3 app.py --config /path/to/config.json`; `--scan` prints the
  current mapping as JSON without starting a server. `--host` and `--port` are
  local development overrides, and the host must be a loopback address.
- Run the native window with `python3 desktop.py --config /path/to/config.json`.
  It wraps the same loopback server with pywebview. The desktop profile is
  stored per user; keep the configured port stable so its webview origin, and
  therefore its UI preferences, do not change.
- `config.json` is the configuration control surface and may be rewritten by
  scripts. Theme choice is the exception: it is a client-local UI preference
  stored in `localStorage` (browser or desktop webview), defaulting to the
  standard dark theme.
- Use the local API for decisions, masks, and placements rather than editing the
  SQLite database while the server is running. POST requests require the
  `X-Picker-Token` CSRF header returned by `GET /api/health`; see the README for
  the API and configuration contract.
- Never move, rename, or edit source images. Decisions, placements, and mask
  strokes are stored separately; mask exports are written to their configured
  folder.

## Configuration

- `config.example.json` is reference material only. Never restore the automatic
  fallback to it. A missing `config.json` must fail cleanly with the helpful
  error from `load_config()`.
- Fix flags are generic: bad face, bad hands, and skintone. Do not reintroduce
  obsolete repair categories.
- The source root in `config.example.json` is an intentional placeholder.
- Update the README when the configuration or API contract changes.

## Security invariants

Keep these when changing the server:

1. Validate the `Host` header, reject foreign `Origin` headers on POST, and
   require `Content-Type: application/json` plus the `X-Picker-Token` CSRF
   header. Keep the loopback-only default.
2. Refuse non-loopback binds for both the config `host` field and `--host`.
   The picker is local-only; do not expose the API to a network.
3. Reject invalid or negative `Content-Length` values, cap POST bodies, and
   keep a read timeout on request handling.
4. File symlinks resolving outside a configured source root are skipped.
   Explicit manifest entries may point outside the source roots by design.
5. The desktop window is another loopback client of the same server. Keep it on
   the local app URL, leave remote debugging off in normal use, and do not add
   a broad JavaScript/Python file bridge. The Host, Origin, and CSRF checks
   apply in desktop mode too.

## Tests and tooling

- `tests/smoke_test.py` is the end-to-end test suite. It builds its own temporary
  library and covers the security guards as well as the core workflow.
- `tests/desktop_test.py` covers the desktop server lifecycle and window
  settings with a fake webview; it does not need a display or pywebview.
- `dev/` is a synthetic sandbox. Keep it free of real images, decisions, and
  personal paths; regenerate it with `tools/make_sandbox.py` when needed.
- Do not add ad-hoc browser/CDP probes that drive a live instance and can mutate
  decisions or masks.

## Naming and themes

- The theme picker offers the default standard dark theme, a light theme, and a
  contributed dark theme. The contributed theme is not the project name. Do not
  use its name in the app title, window title, headers, documentation, or
  package name.
- The theme choice is a client-local UI preference, not part of the JSON config
  or the decision database.

## Platform and license

- Windows and Linux are the primary targets. macOS support is currently
  best-effort, unsigned, and untested; do not treat it as a release blocker.
- The project is licensed GPL-3.0-or-later. Contributions must remain compatible
  with that license.

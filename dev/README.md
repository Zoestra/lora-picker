# Sandbox — synthetic dummy data

Everything in this folder is generated: abstract gradient "mannequin" plates,
two demo reference images, and its own decision database and thumbnail cache.
Nothing here is a real render, and this board is safe to screenshot, break,
or delete.

Run from the repository root:

```bash
python3 tools/make_sandbox.py                    # regenerate 280 images + config
python3 tools/make_sandbox.py --clean            # also wipe sandbox data/cache
python3 app.py --config dev/config.json          # http://127.0.0.1:38120/
python3 desktop.py --config dev/config.json      # native window, same port
```

- `config.json` — four variants, 15 poses, relative paths, port `38120`, and
  three fix flags (`1` bad face, `2` bad hands, `3` skintone).
- `images/` — `character-a_poseNN_vV_NNNN.jpg`, synthetic.
- `references/` — two synthetic master references, bound to variants 1–2
  (`Demo front`) and 3–4 (`Demo side`), so the bound-master behaviour is
  exercised in the sandbox.
- `data/` — sandbox `decisions.db` (safe to wipe).
- `cache/` — sandbox thumbnails (safe to wipe).
- `masks/` — synthetic mask exports (`mask_export_dir`), safe to inspect/wipe.

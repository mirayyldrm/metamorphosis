# CLAUDE.md — Metamorphosis (COMP 4360 midterm)

`SPEC.md` is the single source of truth; read it before changing anything. Decisions already taken are in SPEC §7 "Decisions (Miray, 23 Nov)" — don't ask about them again.

## Working mode (SPEC §0)
- Talk to Miray in **Turkish**. Everything in the repo (code, comments, UI text, README) is **English**.
- Pair programmer and tutor, not ghostwriter: plan a phase → wait for "ok" → build → test → screenshots → commit → Turkish summary (what/where, the image-processing idea, 1–2 likely demo questions).
- Claude writes all code, including the §9 algorithms; never offer Miray code to write. Explain each §9 function line by line in Turkish in the study notes instead.
- Keep `docs/STUDY_NOTES_TR.md` up to date after every phase.

## Commands
```bash
.venv/bin/python src/main.py                         # run the app
.venv/bin/python -m pytest                           # all tests (Qt offscreen)
.venv/bin/python src/main.py --selftest report.txt   # headless self-test (exit 0/1)
.venv/bin/python tools/make_screenshots.py           # checkpoint screenshots -> tests/artifacts/screens/
.venv/bin/python tools/make_icon.py                  # regenerate src/assets/app.ico, app.png, splash.png
.venv/bin/pyinstaller DIP_Midterm.spec --noconfirm --clean && ./dist/DIP_Midterm --selftest selftest_report.txt
.venv/bin/python tools/make_build_kit.py             # DIP_Midterm_build_kit.zip for the Windows PC
.venv/bin/python tools/make_ui_map.py                # docs/ui_map.png (numbered UI map)
.venv/bin/python tools/build_readme.py               # docs/README.pdf from docs/README_source.md (fails if > 2 pages)
.venv/bin/python tools/make_submission.py --from-ci  # DIP_Midterm_MirayYildirim.zip with the exe of HEAD's green CI build
```
Python 3.14 (Homebrew on macOS, python.org 64-bit on Windows; fallback 3.12 per SPEC §2). OpenCV is **5.x** (`opencv-contrib-python-headless`): e.g. `cv2.putText` only accepts 8-bit images.

## Architecture
- `src/core/` — no Qt. `registry.py` (Param/Section/Operation, `register`, `run`), `state.py` (Result timeline: undo/redo/history), `io.py` (unicode-safe read/write), `samples.py` (procedural samples, fixed seed), `pipeline.py` (JSON pipelines, batch), `quality.py` (MSE/PSNR, filter shoot-out), `utils.py`.
- `src/ops/` — pure functions `fn(img, **params) -> new uint8 image`, one module per topic; importing a module registers its operations (`ops.load_all()` fixes the order). Only `ops.load_all()` should import op modules; helpers used by the UI live in `core/`.
- `src/app/` — Qt UI generated from the registry: `main_window.py` (widgets) + mixins `op_flow.py` (preview/apply/undo), `compare.py` (view modes), `pipeline_actions.py`, `file_actions.py`; `op_panel.py`/`op_tree.py`/`param_form.py`; `image_view.py` (zoom/pan, pixel grid, ViewSync); `worker.py` (thread pool for heavy ops); `docks/` (theory + curve/kernel plot, histogram, history, inspector); `dialogs/` (shoot-out, webcam).
- `src/selftest.py` — used to verify the frozen exe.

## Conventions
- Adding an operation = pure function + one `register(Operation(...))` + a test. Formulas are matplotlib mathtext and follow the slides; `tests/test_core.py` renders every one (mathtext lacks e.g. `\bmod`, `\&`).
- Values an op computes itself (Otsu T, preset points) use `Param(found=True)` + the same key in `info`, so the UI shows them.
- Lab ops show their real implementation: `code=lambda p: source(helper, fn, call=...)`. Such functions must be self-contained (only `cv2`, `np` and the helpers passed to `source`); the .spec ships `ops/*.py` so this works in the exe. Never `import` an ops module from `app/` or `core/` (it would register ops out of order).
- Loops over morphology (`while countNonZero(...)`) need a no-change guard: OpenCV erosion never shrinks a set that fills the image.
- `Operation.code` snippets must assign `result`, run as-is on `img`, and use only OpenCV **4.x** calls (the slides' version); `tests/test_code_snippets.py` enforces this. Add new `cv2` names to its allowlist only after checking they exist in 4.x.
- Internal images: uint8, H×W (gray) or H×W×3 (BGR). Never modify the input image.
- Flip naming follows the slides: Flip H = `cv2.flip(img, 0)` (upside-down), Flip V = `cv2.flip(img, 1)` (mirror).
- Accent colors are for stripes/borders/fills only, never body text (contrast on the light theme).
- Every operation call is wrapped; errors go to the status bar and the log, the app never crashes.
- Modules stay under ~400 lines; type hints and docstrings; no dead code.
- No dependencies beyond SPEC §2 without asking. No network, no telemetry, no copyrighted images.

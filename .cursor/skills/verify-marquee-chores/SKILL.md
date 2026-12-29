---
name: verify-marquee-chores
description: Drive the Marquee weekly chore tracker (a single-page web app in index.html) in Playwright WebKit and Chromium at iPhone sizes and prove check-offs, swaps, Start New Week, Monday rollover, sync links, backups, the week PDF, the save warning and the offline cache. Use before and after any change to index.html or sw.js.
---

# Verify the Marquee chore tracker

The app is one static page (`index.html`) plus a service worker (`sw.js`). There is no build step and no backend. All state lives in `localStorage` under `marquee_everett_chores_v2`. Two phones share state only through sync links (`#sync=<base64url JSON>`) and backup files.

## Launch

Run every journey in both browsers with one command from the repo root:

```sh
python3 tests/e2e/run.py
```

The runner starts its own static server on a free `127.0.0.1` port, serves the repo root, launches WebKit and Chromium in parallel (one process each) and tears all of it down when it exits. Ready means the page rendered at least one `[data-today-occ]` button. Exit code 0 means every journey passed.

Useful flags:

- `--browser webkit` or `--browser chromium` runs one browser.
- `--only merge_after_new_week,pdf_save` runs named journeys. `--list` prints them.
- `--out DIR` puts evidence somewhere other than `tests/e2e/artifacts/`.

One-time setup on a new machine: `pip install playwright`, then `python3 -m playwright install webkit chromium`. On Linux WebKit also needs `sudo python3 -m playwright install-deps webkit`.

To look at the app by hand, serve the repo root with `python3 -m http.server 8765 --bind 127.0.0.1` and open `http://127.0.0.1:8765/`.

## Doctor

```sh
python3 tests/e2e/run.py --doctor
```

Read-only. It serves the checkout once, confirms `index.html` and `sw.js` come back, and launches both browsers. Run it first whenever a journey fails for a reason that does not look like app behavior.

## Drive

Each journey is a function in `tests/e2e/run.py` decorated with `@journey`. A `Phone` is one browser context with its own `localStorage`, an iPhone viewport (390x844 or 440x956, touch, mobile), the `America/Los_Angeles` time zone and a pinned clock (`WED`, `NEXT_MON`, `NEXT_WED`). Two phones in one journey model two people.

- Tap with `phone.tap(selector)`, which scrolls the control into view and taps it.
- Read results the way a user sees them: `phone.checked()` (Today's Tasks with `aria-checked="true"`), `phone.split()` (`#heroFranTxt`, `#heroSofaTxt`), `#weekLabel`. Read `phone.stored()` to prove the change was saved.
- `phone.share_link()` taps `#syncBtn` and returns the URL the share sheet received. `phone.open_link(url, "#syncMerge" | "#syncReplace")` opens it on another phone and confirms.
- `legacy_link(url)` rewrites a link into the first-release format. Use it to prove old links still work.
- `phone.set_time(when)` moves the clock and fires `visibilitychange`, which is what happens when the Home Screen app comes back to the front.
- `phone.download(selector)` taps and returns the downloaded file name and bytes.
- The share sheet is stubbed (`window.__shares`). `Phone(run, name, share=False)` removes it to test the download fallback. `failing_storage=True` lets a journey set `window.__failSave = true` so `localStorage.setItem` throws.

Stable handles: `[data-today-occ="<chore>:<Day>"]`, `#choreSwapBtn`, `[data-swap-pick][data-swap-who="Fran|Sofa"]`, `#swapDo`, `#swapUndoBtn`, `#swapClose`, `#resetBtn`, `#resetConfirm`, `#syncBtn`, `#syncMerge`, `#syncReplace`, `#exportBtn`, `#importFile`, `#pdfBtn`, `#pdfDownload`, `#saveWarn`, `#saveWarnBackup`.

The feature map in [features/README.md](features/README.md) lists what each feature must do and which journey proves it.

## Evidence

The runner writes to `--out` (default `tests/e2e/artifacts/`, ignored by git): `results.json` with status, time and error per journey, screenshots named `<browser>-<phone>-<shot>.png`, the shared and downloaded PDFs, and exported backups. Proof standards:

- Drive the real user path: taps, file inputs, links. Do not call app internals to change state.
- Capture the action and the resulting state, and check the saved copy in `localStorage` as well as the screen.
- Any native `alert`, `confirm` or `prompt`, page error or console error fails the journey, because native dialogs do not work in iPhone Home Screen apps.
- For a bug fix, run the new journey against the old commit first and keep that failing log next to the passing one.

## Cleanup

The runner closes its browsers and server on exit. It never touches other processes. Delete the `--out` directory only after the evidence is no longer needed. If a run is interrupted, kill only the `run.py` processes you started.

## Gotchas

- Fixtures and test text must not include any address, unit, size or real-name details. The repo is public.
- Service workers are blocked in every journey except `offline_cache`, so a cached old `index.html` can never mask a change.
- Swaps apply to the live week. The default split is Fran 114 / Sofa 113 minutes. A journey that changes the default chore list must update that expectation on purpose.

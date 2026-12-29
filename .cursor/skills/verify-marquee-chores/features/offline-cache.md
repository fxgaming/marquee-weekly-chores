# Offline cache

The service worker keeps the app available offline and must not keep test or skill files.

## Sub-features

- `shell` caches `index.html`.
- `exclude` never caches `/tests/` or `/.cursor/`.
- `single` leaves exactly one cache version.

## How to get to it (user POV)

- Open the app once online. It then opens offline.

## Driving it with run.py

Preconditions: `Phone(run, "A", service_workers="allow")`.

- **Install.** Wait for `navigator.serviceWorker.controller`, fetch `tests/e2e/run.py`, then list every cache entry. `index.html` is cached, nothing under `/tests/` is, and there is one cache name.
- Journey: `offline_cache`.

## Gotchas

- Bump `CACHE` in `sw.js` with every app change so installed phones pick up the new page.

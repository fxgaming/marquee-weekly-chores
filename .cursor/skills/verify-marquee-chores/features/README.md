# Marquee chore tracker verification map

This directory is the maintained source for verifying what a user can do in the tracker. Read this index, then use the matching feature file as the recipe. Every recipe is a journey in `tests/e2e/run.py`.

## Baseline preconditions

- A fresh `Phone` (empty `localStorage`) on Wednesday of the first tracked week (`WED`) shows Today's Tasks for Wednesday and a Fran 114 / Sofa 113 split.
- Each journey starts its own phones. Nothing is shared between journeys.

## Driving conventions

- Tap controls through `Phone.tap`. Prefer the ids and data attributes listed in the skill.
- Derive expected values from what the user asked for (for example, the newest change wins), never from the code under test.

## Proof and skip reporting

- Each journey prints `PASS` or `FAIL` with the browser, phone size and time.
- Report a journey that could not run with its error. Do not count it as verified through another path.

## Features

- [Check off](./check-off.md): tapping a chore in Today's Tasks, persistence, uncheck.
- [Swap and undo](./swap.md): the swap picker, the new split, persistence, Undo.
- [Start New Week and Monday rollover](./new-week.md): manual reset with the in-app dialog, automatic Monday rollover, history.
- [Sync links](./sync.md): Replace, Smart Merge, unchecks and resets across phones, old links, link size.
- [Backup](./backup.md): Export .json and Import .json, old backups.
- [Week PDF](./pdf.md): share sheet and download fallback.
- [Save warning](./save-warning.md): what happens when the phone cannot save.
- [Offline cache](./offline-cache.md): the service worker.

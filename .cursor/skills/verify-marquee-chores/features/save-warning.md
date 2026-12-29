# Save warning

When the phone refuses to save (storage full or blocked), the app keeps working, shows a warning at the top with "Back Up Now", and hides it as soon as a save works again.

## Sub-features

- `warn` appears on the first failed save and does not block taps.
- `backup` downloads what is on screen, including changes that were never saved.
- `recover` hides the warning after the next successful save, and everything is saved.

## How to get to it (user POV)

- It appears by itself. "Back Up Now" is `#saveWarnBackup`.

## Driving it with run.py

Preconditions: `Phone(run, "A", failing_storage=True)`.

- **Fail.** Set `window.__failSave = true` and check off a chore. `#saveWarn` is visible. Check another; both stay checked.
- **Backup.** `phone.download("#saveWarnBackup")`. The file's `done` has both check-offs.
- **Recover.** Set `window.__failSave = false` and check a third chore. The warning hides. After a reload all three are checked.
- Journey: `save_failure_warning` (both phone sizes, screenshot `save-warning`).

## Gotchas

- The failure is injected by wrapping `Storage.prototype.setItem`, the same call the app uses.

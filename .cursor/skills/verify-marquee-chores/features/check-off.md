# Check off

A user taps a chore in Today's Tasks to mark it done and taps again to undo it. The change stays after the app is closed and reopened.

## Sub-features

- `check` marks the chore done and saves it.
- `persist` keeps it after a reload.
- `uncheck` clears it and saves the clear.

## How to get to it (user POV)

- Tap a chore card in Today's Tasks.

## Driving it with run.py

Preconditions: a fresh phone at `WED`.

- **Check.** `phone.toggle(key)`. The card's `aria-checked` becomes `true` and `stored()["done"][key]` is set.
- **Persist.** `phone.reload()`. The card is still checked.
- **Uncheck.** Tap again. The card is unchecked and the saved copy no longer has it.
- Journey: `check_off` (both phone sizes).

## Gotchas

- Checking can raise a toast (room done, goal reached). It does not block the next tap.

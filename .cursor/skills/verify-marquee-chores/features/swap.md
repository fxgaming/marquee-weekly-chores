# Swap and undo

A user trades one of Fran's chores for one of Sofa's for the current week, sees the new minute split before confirming, and can undo it.

## Sub-features

- `picker` shows both columns and a live preview of the new split.
- `swap` moves the minutes and updates the split bar.
- `persist` keeps the swap after a reload.
- `undo` restores the default 114/113 split.

## How to get to it (user POV)

- Tap "Swap chores between Fran & Sofa" (`#choreSwapBtn`).

## Driving it with run.py

Preconditions: a fresh phone at `WED`.

- **Pick.** `phone.swap(shot="swap-picker")` taps the first Fran chore and the first Sofa chore, screenshots the picker, then taps `#swapDo`.
- **Result.** `phone.split()` changes, still sums to 227 and matches the picker preview.
- **Persist and undo.** Reload, reopen the picker, tap `#swapUndoBtn`. The split reads 114/113.
- Journey: `swap_and_undo` (both phone sizes).

## Gotchas

- Pinned ("Preferred") chores can be swapped too. Multi-day chores move as a whole.

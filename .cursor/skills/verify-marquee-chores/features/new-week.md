# Start New Week and Monday rollover

Start New Week clears this week's check-offs after an in-app confirmation, saves a recap to history and ends any swaps. On Monday the app moves to the new week by itself and goes back to the default split.

## Sub-features

- `dialog` is an in-app dialog, never a native confirm.
- `reset` clears check-offs, keeps history, restores 114/113.
- `rollover` moves to the new week on Monday, archives last week and keeps its check-offs in last week.

## How to get to it (user POV)

- Tap "Start New Week" (`#resetBtn`), then "Reset Week" (`#resetConfirm`).
- Open the app on or after Monday.

## Driving it with run.py

Preconditions: a phone at `WED` with two check-offs and a swap.

- **Reset.** Tap `#resetBtn`, screenshot, tap `#resetConfirm`. No chore is checked, the split is 114/113, history for the week has `doneCount` 2, and a reload keeps it cleared. Journey: `start_new_week`.
- **Rollover.** `phone.set_time(NEXT_MON)`. `#weekLabel` shows Jan 4, nothing is checked, the split is 114/113 and last week is in history. Journey: `monday_rollover`.

## Gotchas

- The rollover runs on `visibilitychange`, `focus`, a one-minute timer and on load. `set_time` fires `visibilitychange`.

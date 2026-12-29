# Sync links

One phone shares a link and the other opens it and picks Smart Merge or Replace. Replace copies the sender's week. Smart Merge combines both phones, and for each chore-day the newest intentional change wins: a check-off, an uncheck, or Start New Week.

## Sub-features

- `replace` makes the receiver match the sender, swaps included.
- `merge-add` combines check-offs from both phones.
- `merge-uncheck-mine` keeps the receiver's newer uncheck.
- `merge-uncheck-theirs` brings the sender's newer uncheck.
- `merge-after-reset` keeps a week cleared by Start New Week clear when an older link arrives, and still accepts check-offs made after the reset.
- `merge-last-week` puts a last-week link's check-offs in last week, not this week.
- `merge-past-view` merges correctly while the receiver is looking at another week.
- `legacy-link` accepts links from the first release.
- `link-size` keeps a busy week's link well under 8000 characters.

## How to get to it (user POV)

- Tap "Sync to Fran / Sofa" (`#syncBtn`) and send the link. Open it on the other phone and choose "Smart Merge" (`#syncMerge`) or "Replace with Shared Week" (`#syncReplace`).

## Driving it with run.py

Preconditions: two phones, A and B, at the same pinned time. Move one phone's clock with `phone.ctx.clock.fast_forward("01:00")` so its change is the newer one.

- **Replace.** Journey `sync_replace`. B ends with exactly A's check-offs and split.
- **Merge add and old links.** Journey `sync_merge_adds`. B has both check-offs. A third phone merges `legacy_link(url)` and gets them too.
- **Uncheck, receiver side.** Journey `merge_keeps_my_uncheck`. B unchecks after merging; a later link from A, new or old format, does not bring it back.
- **Uncheck, sender side.** Journey `merge_brings_their_uncheck`. A unchecks after B merged; B loses the check-off.
- **After Start New Week.** Journey `merge_after_new_week`. B resets, then merges A's older link in both formats and stays empty; A's later check-off still arrives.
- **Last week's link.** Journey `merge_last_week_link`. After B rolls to Monday, A's Wednesday link lands in last week only.
- **Viewing another week.** Journey `merge_while_viewing_past_week`. B on last week's view merges A's link; this week holds both phones' check-offs and last week gains none.
- **Link size.** Journey `sync_link_length` records `sync_link_chars` in `results.json`.

## Gotchas

- "Newest" uses each phone's own clock. A phone with a wrong clock can win or lose a merge it should not.
- The receiver sees the sync dialog only when the URL hash starts with `#sync=`.

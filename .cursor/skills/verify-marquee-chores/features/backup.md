# Backup

Export .json downloads everything on the phone. Import .json restores it on any phone, including backups made by the first release.

## Sub-features

- `export` downloads a `.json` file with check-offs and swaps.
- `import` restores check-offs and the swapped split.
- `legacy-import` restores an old backup with the default split.

## How to get to it (user POV)

- Tap "Export .json" (`#exportBtn`) and "Import .json" (`#importBtn`, file input `#importFile`).

## Driving it with run.py

Preconditions: phone A at `WED` with two check-offs and a swap.

- **Export.** `phone.download("#exportBtn")` returns the file. It is saved under `--out`.
- **Import.** Phone B sets the file on `#importFile`. B shows the same check-offs and split.
- **Old backup.** Phone C imports the same backup cut down to first-release fields. Check-offs come back and the split is 114/113.
- Journey: `backup_import`.

## Gotchas

- The file input is hidden. Set files on `#importFile` directly, which is what the button opens.

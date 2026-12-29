# Week PDF

"Save Week PDF" builds a one-page PDF in the browser and hands it to the share sheet so it can be saved to Files. Without a share sheet, a sheet with Open and Download appears.

## Sub-features

- `share` passes one `application/pdf` file to the share sheet.
- `download` downloads the same one-page PDF when sharing is not available.

## How to get to it (user POV)

- Tap "Save Week PDF" (`#pdfBtn`).

## Driving it with run.py

Preconditions: a phone at `WED` with one check-off.

- **Share.** Tap `#pdfBtn`. `window.__shares[0].files[0]` is a `.pdf` that starts with `%PDF-` and has one page.
- **Download.** With `share=False`, tap `#pdfBtn`, then `#pdfDownload`. The download is a one-page PDF.
- Journey: `pdf_save`. The shared PDF is saved as `<browser>-<phone>-week.pdf`.

## Gotchas

- Page count is read from `/Type /Page` objects in the file.

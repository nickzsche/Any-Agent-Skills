---
name: office-metadata-scrubber
description: Use when a .docx or .xlsx must go out without tracked changes, comments or author names.
---

# Office Metadata Scrubber

Removes tracked changes, comments and author fields from `.docx` and `.xlsx`
files in place, keeping a `.bak` copy. Use it before sending a contract
draft, a review copy or a spreadsheet that passed through several hands. It
does not inspect PDFs, ODT, embedded images with EXIF or document properties
beyond creator/last-modified-by.

## When to use

- Sending a contract that still shows "Insert: ... [Reviewer 2]" marks.
- Sharing a budget workbook where cell comments name people.
- Publishing a template that was built by copying an internal file.

Not for: redacting content itself (delete the text first), PDFs (use a PDF
tool), or files inside a signed/encrypted container.

## Inputs

- One or more `.docx` / `.xlsx` paths.
- `--dry-run` to list what would change without writing.

## Steps

1. Close the file in Word/Excel; an open file may be locked.
2. Run with `--dry-run` first to see which parts change.
3. Run without `--dry-run`. Each file is rewritten in place and a backup
   `FILE.docx.bak` / `FILE.xlsx.bak` is left beside it.
4. Open the result and confirm: Review pane is empty, no comment balloons,
   File → Properties shows no author.
5. Delete the `.bak` files once verified; they still contain the original
   metadata.

## Expected output

Per file: number of changed parts and their names (`-` removed, `~`
rewritten), or `clean`.

## Worked example

```bash
$ python3 scripts/strip_office_meta.py contract.docx
contract.docx: changed 3 part(s)
  - word/comments.xml
  ~ word/document.xml
  ~ docProps/core.xml
```

The comments part is dropped, `document.xml` loses its tracked changes
(inserted text kept, deleted text removed) and the author fields in
`core.xml` are cleared. A second run prints `contract.docx: clean`.

## Failure cases

- **Encrypted or password-protected files** are not valid zip archives;
  the script raises `not a valid Office (zip) file` and leaves them alone.
- **Tracked moves** (`<w:moveFrom>`/`<w:moveTo>`) are not handled; check
  the Review pane after running on documents with moved paragraphs.
- **Excel threaded comments** are dropped by part name; a producer that
  stores them under a different path leaves them in — open and check.
- **Other extensions** (`.doc`, `.pptx`) raise `only .docx/.xlsx`.
- **Content itself is not redacted**: deleted text is gone, but anything
  still visible in the document stays.

## Verify

```bash
python3 scripts/strip_office_meta.py --self-test
```

Builds a minimal docx with an insertion, a deletion, a comments part and
author fields; asserts the deletion and comments are gone, the insertion
survives, the `.bak` exists and a second run reports no changes.

---
name: pdf-signature-coverage
description: Use when a signed PDF must be checked for changes made after signing, when a viewer says "valid" but also "not the whole document", or when a PDF has several signatures and it matters what each person signed.
---

# PDF Signature Coverage

Shows which bytes each PDF signature covers and which objects were changed after it, and writes out the
exact file that each person signed. The traps:

- **"Signature is valid" is about the covered bytes, not about the page you see.** A PDF can be extended
  at its end. An appended object with the same number replaces the signed one, and the signature stays valid.
- **The last signature covers the whole file, the earlier ones do not.** If a page was changed between two
  signatures, both are valid, but the two people signed different texts.
- **Bytes after a signature are normal.** A second signature, a time stamp or validation data (`/DSS`) is
  added the same way. What counts is which objects changed, not that the file grew.
- **`/ByteRange` is written by the signer's software and can be wrong.** The gap must be exactly the
  `/Contents` value. A wider gap is unsigned space.
- **`/M` is the clock of the signer's computer.** Only a time stamp token shows when the signature existed.
- **`openssl cms -verify` without `-binary` fails on a good signature.** It converts line ends first.

## When to use

- "Was this contract changed after we signed it?"
- `pdfsig` prints `Not total document signed`, or Acrobat says that there were changes.
- Two signed copies of the same document show different text.

Not for: trust in the certificate or its revocation (step 4 shows where that starts), signing a PDF, scanned
signatures (an image, nothing to check), or signatures in a separate `.p7s` or `.asc` file.

## Inputs

- The PDF as received. A copy from "Print to PDF" or a PDF optimizer has no usable signature any more.
- `--extract DIR` writes per signature `sigN.p7s`, `sigN.signed.bin` and `sigN.revision.pdf`.
- `--json` for the full list of changes. The text output cuts long lists of `ok` objects.

## Steps

1. Run the check and write the parts to a new folder:

   ```bash
   python3 scripts/pdf_sig_coverage.py --extract /tmp/sigs examples/contract.pdf
   ```

2. Read `findings` first, then the `later` lines:

   | Line | Meaning |
   |---|---|
   | `[error] digest` | The covered bytes were changed. The signature is broken |
   | `[error] gap`, `byte-range` | Part of the file is unsigned by construction. Do not accept it |
   | `[error] boundary` | The signed part is not a complete PDF. Compare with another tool |
   | `[error] empty` | Prepared for a signature, never signed |
   | `later [error]` | A page, its content, a font or an image has another version than the signed one |
   | `later [error] switched` | The update activates an object that was hidden in the signed part |
   | `later [warning]` | Form value, annotation, look of a field. Often intended, look at it |
   | `later [ok]` | New signature, validation data, metadata, or an object that replaces nothing |

3. For each `later [error]` or `[warning]`, compare the signed version with the current one. Compare images as
   well as text, because a font or an overlay changes the look and not the text:

   ```bash
   pdftotext -layout /tmp/sigs/sig1.revision.pdf - | diff - <(pdftotext -layout examples/contract.pdf -)
   pdftoppm -r 80 -png /tmp/sigs/sig1.revision.pdf /tmp/sigs/before
   pdftoppm -r 80 -png examples/contract.pdf /tmp/sigs/after
   ```

4. Check the cryptography. The digest line alone is not proof: anyone can write a new digest into the file.

   ```bash
   openssl cms -verify -binary -inform DER -in /tmp/sigs/sig1.p7s -content /tmp/sigs/sig1.signed.bin -noverify -out /dev/null
   ```

   `-noverify` skips only the trust in the certificate. For that, replace it with `-CAfile` and the root
   certificate from the issuer, plus `-purpose any`. For `adbe.pkcs7.sha1` leave out `-content`. For `ETSI.RFC3161` use
   `openssl ts -verify -token_in -in sigN.p7s -data sigN.signed.bin -CAfile root.pem`.

5. Report per person: what they signed (`sigN.revision.pdf`), what changed later, and what you did not check.

## Expected output

One block per signature, oldest first: name from the certificate, covered bytes, digest, time, findings,
later changes. The last line counts the errors. Exit code 1 if there is an error, 0 if not, 2 if the file
cannot be read or has no signature.

## Worked example

`examples/contract.pdf` is a made-up contract with two signatures from throwaway certificates. `pdfsig` says
`Signature is Valid.` for both:

```bash
$ python3 scripts/pdf_sig_coverage.py --extract /tmp/sigs examples/contract.pdf
signature 1: Anna Example (Buyer) (object 8, field Buyer, adbe.pkcs7.detached)
    covers: bytes 0..5513 of 10772, 5259 bytes were added later
    digest: sha256 matches the covered bytes
    time: D:20261225010700+03'00' (clock of the signer, no time stamp)
    later [ok] changed: 3 page (only /Annots), 6 form
    later [ok] added: 9 signature field, 10 signature
    later [error] changed object 4, page content: the page shows something else than what was signed
signature 2: Nordwind Example Ltd (object 10, field Supplier, adbe.pkcs7.detached)
    covers: bytes 0..10772 of 10772, the whole file
    digest: sha256 matches the covered bytes
    time: D:20261225010800+03'00' (clock of the signer, no time stamp)
examples/contract.pdf: 2 signatures, 1 errors
$ pdftotext -layout /tmp/sigs/sig1.revision.pdf - | diff - <(pdftotext -layout examples/contract.pdf -)
4c4
< Total price: EUR 1,200.00
---
> Total price: EUR 12,000.00
$ openssl cms -verify -binary -inform DER -in /tmp/sigs/sig1.p7s -content /tmp/sigs/sig1.signed.bin -noverify -out /dev/null
CMS Verification successful
```

How to read it:

- **The buyer signed EUR 1,200.00, not 12,000.00.** Object 4, the text of the page, was replaced after the
  first signature. The buyer's signature is correct for `sig1.revision.pdf`.
- **The supplier signed the changed version.** The second signature covers the whole file and says nothing
  about the first one.
- The other changes (page list of annotations, form, new field) are what every second signature does.
- Both times come from the signers' computers. They do not prove the order. The byte ranges do: signature 2
  covers signature 1.

## Failure cases

- **`no signature found`, but the viewer shows one.** It is an image, or the file was saved again without the
  signature. Ask for the original file. An empty field is reported in the same line.
- **`note: the file is encrypted` or `object stream(s) could not be read`.** The list of changes is
  incomplete, coverage and digest are still correct. Compare the revisions as images (step 3) with the password.
- **`digest: not checked`.** The signature has no digest attribute, uses a hash that Python does not have, or
  is the old `adbe.x509.rsa_sha1` type. `openssl cms` (step 4) checks the first two, `pdfsig` the third.
- **`later [error]` for an `XObject`, but both versions look the same.** Some programs redraw the look of a
  signature field when it is signed, and the drawing is shared. Confirm with the images from step 3.
- **An overlay that is `ok`.** A new signature field may be drawn over text. The line then says `visible at`
  with its position in points. Look at that place.
- **Files that only a damaged-file repair can open.** The tool takes the last definition of an object as the
  current one, and reads switches only from classic `xref` tables, not from compressed ones. If the result is
  `ok` but the images from step 3 differ, trust the images.

## Verify

```bash
$ python3 scripts/pdf_sig_coverage.py --self-test
self-test ok
```

The tool was compared with `pdfsig` 24.02 on the 134 test PDFs of the pyHanko project. The covered ranges
of the 53 comparable signatures are equal, and none of the 42 that `pdfsig` calls valid gets a digest error. 3,000
randomly damaged files caused no crash.
On your own file, `sigN.revision.pdf` must open, and `openssl cms -verify` must say
`CMS Verification successful` for each signature you call valid.

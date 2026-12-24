#!/usr/bin/env python3
"""Strip tracked changes and comments from .docx and .xlsx files, in place.

Usage: python3 strip_office_meta.py FILE [FILE ...] [--dry-run]

- docx: drops word/comments*.xml, removes <w:del> (deleted text gone) and the
  <w:ins> wrappers (inserted text kept), clears dc:creator / cp:lastModifiedBy.
- xlsx: drops xl/comments*.xml, xl/threadedComments/*, clears the same author fields.
- Keeps a backup copy as FILE.docx.bak next to the file before writing.

Zip member names vary by producer; a missing part is simply skipped. Encrypted
or non-Office files raise SystemExit and are never touched.

ponytail: regex over raw XML, not a real XML parser; <w:ins>/<w:del> are never
nested in valid documents, so a non-greedy block match is enough.
"""
from __future__ import annotations

import re
import shutil
import sys
import zipfile
from pathlib import Path

W_DEL = re.compile(r"<w:del\b[^>]*>.*?</w:del>", re.S)
W_INS = re.compile(r"</?w:ins\b[^>]*>")
CORE = re.compile(r"<(dc:creator|cp:lastModifiedBy)\b[^>]*>.*?</\1>", re.S)
DROP_PARTS = ("word/comments", "xl/comments", "xl/threadedComments/")


def fix_docx_document(xml: str) -> str:
    return W_INS.sub("", W_DEL.sub("", xml))


def process(path: Path, dry_run: bool = False) -> list[str]:
    if not path.exists():
        raise FileNotFoundError(2, "No such file or directory", str(path))
    if path.suffix.lower() not in (".docx", ".xlsx"):
        raise SystemExit(f"error: {path}: only .docx/.xlsx")
    try:
        with zipfile.ZipFile(path) as z:
            items = [(i, z.read(i.filename)) for i in z.infolist()]
    except zipfile.BadZipFile:
        raise SystemExit(f"{path}: not a valid Office (zip) file — encrypted or corrupt?")

    changed: list[str] = []
    kept: list[tuple[zipfile.ZipInfo, bytes]] = []
    for info, data in items:
        name = info.filename
        if name.startswith(DROP_PARTS):
            changed.append(f"- {name}")
            continue
        if name.endswith(".xml"):
            try:
                xml = data.decode("utf-8")
            except UnicodeDecodeError:
                kept.append((info, data))
                continue
            fixed = fix_docx_document(xml) if name == "word/document.xml" else CORE.sub("", xml)
            if fixed != xml:
                changed.append(f"~ {name}")
                data = fixed.encode("utf-8")
        kept.append((info, data))

    if changed and not dry_run:
        shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for info, data in kept:
                zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
                zi.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(zi, data)
    return changed


def main(argv: list[str]) -> int:
    dry = "--dry-run" in argv
    files = [Path(a) for a in argv if not a.startswith("--")]
    if not files:
        raise SystemExit(__doc__)
    for p in files:
        changes = process(p, dry_run=dry)
        tag = "would change" if dry else "changed"
        print(f"{p}: {tag} {len(changes)} part(s)" if changes else f"{p}: clean")
        for c in changes:
            print("  " + c)
    return 0


def _self_test() -> None:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    import tempfile

    doc = ('<?xml version="1.0"?><w:document><w:body>'
           '<w:p><w:r><w:t>keep</w:t></w:r>'
           '<w:ins w:id="1" w:author="A"><w:r><w:t>added</w:t></w:r></w:ins>'
           '<w:del w:id="2" w:author="A"><w:r><w:delText>gone</w:delText></w:r></w:del>'
           '</w:p></w:body></w:document>')
    fixed = fix_docx_document(doc)
    assert "added" in fixed and "gone" not in fixed and "keep" in fixed, fixed
    assert "<w:ins" not in fixed
    core = '<cp:coreProperties><dc:creator>Secret Author</dc:creator><cp:lastModifiedBy>X</cp:lastModifiedBy><dc:title>t</dc:title></cp:coreProperties>'
    c = CORE.sub("", core)
    assert "Secret" not in c and "X</cp" not in c and "<dc:title>t</dc:title>" in c, c
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "a.docx"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("[Content_Types].xml", "<Types/>")
            z.writestr("word/document.xml", doc)
            z.writestr("word/comments.xml", "<comments/>")
            z.writestr("docProps/core.xml", core)
        ch = process(p)
        assert any("comments.xml" in c for c in ch), ch
        assert p.with_suffix(".docx.bak").exists()
        with zipfile.ZipFile(p) as z:
            names = z.namelist()
            body = z.read("word/document.xml").decode()
        assert "word/comments.xml" not in names, names
        assert "gone" not in body and "added" in body
        assert process(p) == []  # idempotent
    print("strip_office_meta self-test ok")


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        if "--self-test" in sys.argv:
            _self_test()
        else:
            raise SystemExit(main(sys.argv[1:]))
    except OSError as e:
        raise SystemExit(_file_error(e))

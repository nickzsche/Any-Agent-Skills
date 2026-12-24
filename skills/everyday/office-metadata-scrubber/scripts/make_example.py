#!/usr/bin/env python3
"""Build examples/contract.docx: a minimal docx with an insertion, a deletion,
a comments part and author fields. Re-run only if the example must change."""
import zipfile
from pathlib import Path

DOC = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
       '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
       '<w:p><w:r><w:t xml:space="preserve">The vendor shall deliver </w:t></w:r>'
       '<w:ins w:id="1" w:author="Reviewer 1" w:date="2026-03-01T10:00:00Z">'
       '<w:r><w:t>within ten business days</w:t></w:r></w:ins>'
       '<w:r><w:t xml:space="preserve"> and </w:t></w:r>'
       '<w:del w:id="2" w:author="Reviewer 1" w:date="2026-03-01T10:01:00Z">'
       '<w:r><w:delText>notify by fax</w:delText></w:r></w:del>'
       '<w:r><w:t xml:space="preserve"> invoice monthly.</w:t></w:r></w:p>'
       '<w:p><w:r><w:commentRangeStart w:id="0"/><w:t>Payment terms are net 30.</w:t>'
       '<w:commentRangeEnd w:id="0"/></w:r></w:p>'
       '</w:body></w:document>')
COMMENTS = ('<?xml version="1.0" encoding="UTF-8"?>'
            '<w:comments xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:comment w:id="0" w:author="Reviewer 2" w:initials="R2"><w:p><w:r><w:t>Net 45 per the call?</w:t></w:r></w:p></w:comment>'
            '</w:comments>')
CORE = ('<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:creator>Reviewer 1</dc:creator>'
        '<cp:lastModifiedBy>Reviewer 2</cp:lastModifiedBy><dc:title>Contract draft</dc:title></cp:coreProperties>')
TYPES = ('<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>'
         '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
         '<Override PartName="/word/comments.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"/>')

out = Path(__file__).resolve().parents[1] / "examples" / "contract.docx"
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, "w") as z:  # ZipInfo has a fixed 1980 date, so reruns are byte-identical
    z.writestr(zipfile.ZipInfo("[Content_Types].xml"), TYPES)
    z.writestr(zipfile.ZipInfo("word/document.xml"), DOC)
    z.writestr(zipfile.ZipInfo("word/comments.xml"), COMMENTS)
    z.writestr(zipfile.ZipInfo("docProps/core.xml"), CORE)
print(out)

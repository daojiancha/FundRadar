import asyncio

import pytest
from test_documents import selection

from fundradar import documents
from fundradar.evidence import attach_documents, enrich
from fundradar.history import compare
from fundradar.models import AIOptions, ExposureIndex
from fundradar.pipeline import DEMO_TIME
from fundradar.report import build_report, render


def test_unavailable_ocr_fails_closed(monkeypatch):
    monkeypatch.setattr(documents, "ocr_ready", lambda: False)

    def empty(raw):
        raise documents.NoText

    monkeypatch.setattr(documents, "extract", empty)
    with pytest.raises(ValueError, match="OCR"):
        documents.read_pdf(b"%PDF-1.7", True)


def test_scan_local_only(tmp_path, monkeypatch):
    s = selection()
    s.counts = {"input": 1}
    f = tmp_path / "test.pdf"
    f.write_bytes(b"%PDF-1.7")
    monkeypatch.setattr(
        documents, "read_pdf", lambda b, ocr: ("证券代码：600036。拟转让3000股。", [1])
    )
    attach_documents(s, {str(s.events[0].url): f}, ocr=True)
    result = build_report(
        s,
        ExposureIndex(
            targets=set(), direct=set(), by_stock={}, missing_funds=[], warnings=[]
        ),
        DEMO_TIME,
        24,
    )

    async def unexpected(*args):
        pytest.fail("OCR must not be sent to a model")

    monkeypatch.setattr("fundradar.evidence.annotate", unexpected)
    asyncio.run(enrich(result, s, AIOptions(enabled=True)))
    compare(result, tmp_path)
    e = result.events[0]
    assert e.ocr_pages == [1] and e.excerpt and not e.numbers
    assert "OCR" in render(result)


def test_ocr_never_replaces_embedded_text(monkeypatch):
    monkeypatch.setattr(documents, "extract", lambda raw: "原始文本。")
    assert documents.read_pdf(b"", True) == ("原始文本。", [])


def test_image_only_pdf_has_no_text():
    import io

    import pypdfium2

    doc = pypdfium2.PdfDocument.new()
    doc.new_page(100, 100)
    out = io.BytesIO()
    doc.save(out)
    with pytest.raises(documents.NoText):
        documents.read_pdf(out.getvalue(), False)
    if documents.ocr_ready():
        with pytest.raises(documents.NoText, match="OCR"):
            documents.read_pdf(out.getvalue(), True)


def test_import_keeps_scan_provenance(tmp_path, monkeypatch):
    import base64

    from fundradar import studio
    from fundradar.report import save

    s = selection()
    s.counts = {"input": 1}
    save(
        build_report(
            s,
            ExposureIndex(
                targets=set(), direct=set(), by_stock={}, missing_funds=[], warnings=[]
            ),
            DEMO_TIME,
            24,
        ),
        tmp_path,
    )
    asyncio.run(
        studio.execute(
            tmp_path, "save", {"settings": {"stocks": ["SH.600036"], "ocr": True}}
        )
    )

    def read(raw, ocr):
        assert ocr and raw.startswith(b"%PDF-")
        return "\f证券代码：600036。拟转让100股。", [2]

    monkeypatch.setattr(studio, "read_pdf", read)
    url = str(s.events[0].url)
    asyncio.run(
        studio.execute(
            tmp_path,
            "import",
            {"url": url, "data": base64.b64encode(b"%PDF-test").decode()},
        )
    )
    (path,) = (tmp_path / "documents").glob("*.ocrtext")
    attach_documents(s, {url: path})
    assert s.events[0].ocr_pages == [2] and s.events[0].pdf_pages_read == 2
    assert not list(tmp_path.rglob("*.pdf"))

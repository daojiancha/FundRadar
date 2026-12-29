"""Short-lived PDFium process. Input and output travel through pipes/files only."""

import re
import sys
from pathlib import Path


def recognize(page, api):
    width, height = page.get_size()
    if not (5 <= width <= 4000 and 5 <= height <= 4000):
        raise ValueError
    bitmap = page.render(scale=min(2.5, 2200 / max(width, height)), grayscale=True)
    pixels = bytes(bitmap.buffer)
    api.SetImageBytes(pixels, bitmap.width, bitmap.height, 1, bitmap.stride)
    value = api.GetUTF8Text()
    bitmap.close()
    return value if api.MeanTextConf() >= 65 else ""


def main():
    import pypdfium2 as pdfium

    raw = sys.stdin.buffer.read(8_000_001)
    doc = pdfium.PdfDocument(raw)
    pages = []
    api = None
    if "--ocr" in sys.argv:
        import tesserocr

        api = tesserocr.PyTessBaseAPI(
            path=str(Path(sys.prefix) / "share" / "fundradar-ocr"),
            lang="chi_sim",
            psm=tesserocr.PSM.SINGLE_BLOCK,
        )
    for i in range(min(2 if api else 5, len(doc))):
        page = doc[i]
        text = page.get_textpage()
        if text.count_chars() > 300000:
            raise ValueError
        value = (recognize(page, api) if api else text.get_text_bounded()).replace(
            "\f", " "
        )
        lines = [s.strip() for s in value.splitlines() if s.strip()]
        if lines and lines[0] == str(i + 1):
            lines.pop(0)
        if lines and lines[-1] == str(i + 1):
            lines.pop()
        # Rejoin Chinese line wraps without inserting spaces in numbers.
        value = "\n".join(lines)
        value = re.sub(r"(?<=[\u3400-\u9fff，、：])\n(?=[\u3400-\u9fff0-9])", "", value)
        pages.append(value)
        text.close()
        page.close()
    if api:
        api.End()
    doc.close()
    data = "\f".join(pages).encode()
    if len(data) > 2_000_000:
        raise ValueError
    sys.stdout.buffer.write(data)


if __name__ == "__main__":
    main()

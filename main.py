"""Extract text from PDFs in samplefolder/ using pypdf with OCR fallback via pytesseract and Pillow."""

from __future__ import annotations

import io
import logging
import re
import sys
from pathlib import Path

from PIL import Image
from pypdf import PdfReader
import pypdfium2 as pdfium
import pytesseract

GLYPH_CODE_RE = re.compile(r"/g\d+")


def needs_ocr(text: str) -> bool:
    """Return True if extracted PDF text is empty or mostly unmapped /gXX glyph codes."""
    stripped = text.strip()
    if not stripped:
        return True
    glyph_hits = len(GLYPH_CODE_RE.findall(stripped))
    return glyph_hits >= 10


def ocr_page_via_render(pdf_doc: pdfium.PdfDocument, page_index: int, dpi: int = 200) -> str:
    """Render a PDF page to a PIL Image and run Tesseract OCR."""
    page = pdf_doc[page_index]
    scale = dpi / 72.0
    bitmap = page.render(scale=scale)
    pil_image: Image.Image = bitmap.to_pil()
    return pytesseract.image_to_string(pil_image)


def ocr_embedded_images(reader_page) -> str:
    """Fallback OCR on embedded images extracted by pypdf."""
    chunks: list[str] = []
    for img_file in reader_page.images:
        with Image.open(io.BytesIO(img_file.data)) as img:
            text = pytesseract.image_to_string(img).strip()
            if text:
                chunks.append(text)
    return "\n".join(chunks)


def extract_pdf(pdf_path: Path) -> tuple[str, dict[str, int]]:
    """Extract full text from a PDF, falling back to OCR on pages without usable text."""
    reader = PdfReader(str(pdf_path))
    pdf_doc = pdfium.PdfDocument(str(pdf_path))
    pages_out: list[str] = []
    stats = {"pages": len(reader.pages), "pypdf_pages": 0, "ocr_pages": 0}

    try:
        for idx, page in enumerate(reader.pages):
            raw_text = page.extract_text() or ""
            if needs_ocr(raw_text):
                try:
                    page_text = ocr_page_via_render(pdf_doc, idx)
                except Exception:
                    page_text = ocr_embedded_images(page)
                method = "OCR"
                stats["ocr_pages"] += 1
            else:
                page_text = raw_text
                method = "pypdf"
                stats["pypdf_pages"] += 1

            pages_out.append(f"--- Page {idx + 1} ({method}) ---\n{page_text.strip()}")
    finally:
        pdf_doc.close()

    return "\n\n".join(pages_out) + "\n", stats


def main(argv: list[str]) -> int:
    # Suppress noisy pypdf warnings about non-standard font dictionaries when OCR handles them.
    logging.getLogger("pypdf").setLevel(logging.ERROR)

    base_dir = Path(__file__).resolve().parent
    input_dir = base_dir / "samplefolder"
    output_dir = base_dir / "extracted_text"

    if len(argv) > 1:
        pdf_paths = [Path(arg).resolve() for arg in argv[1:]]
    else:
        pdf_paths = sorted(input_dir.glob("*.pdf"))

    if not pdf_paths:
        print(f"No PDF files found in {input_dir}")
        return 1

    output_dir.mkdir(parents=True, exist_ok=True)

    for pdf_path in pdf_paths:
        if not pdf_path.is_file():
            print(f"Skipping missing file: {pdf_path}")
            continue

        print(f"Processing {pdf_path.name}...")
        text, stats = extract_pdf(pdf_path)
        out_path = output_dir / f"{pdf_path.stem}.txt"
        out_path.write_text(text, encoding="utf-8")

        print(
            f"  Done: {stats['pages']} pages "
            f"({stats['pypdf_pages']} pypdf, {stats['ocr_pages']} OCR), "
            f"{len(text)} chars -> {out_path.relative_to(base_dir)}"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

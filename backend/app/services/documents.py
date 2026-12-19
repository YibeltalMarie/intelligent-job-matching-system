"""Text extraction from uploaded CV files (PDF, DOCX, TXT)."""

from __future__ import annotations

import io
from pathlib import Path


class UnsupportedDocument(ValueError):
    pass


def extract_text(filename: str, data: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        import pymupdf

        with pymupdf.open(stream=data, filetype="pdf") as doc:
            text = "\n".join(page.get_text() for page in doc)
    elif suffix == ".docx":
        import docx

        document = docx.Document(io.BytesIO(data))
        parts = [p.text for p in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text for cell in row.cells))
        text = "\n".join(parts)
    elif suffix in {".txt", ".md"}:
        text = data.decode("utf-8", errors="replace")
    else:
        raise UnsupportedDocument(f"unsupported file type '{suffix}'; use PDF, DOCX or TXT")
    text = "\n".join(line.rstrip() for line in text.splitlines())
    if not text.strip():
        raise UnsupportedDocument("no text could be extracted (scanned PDFs need OCR first)")
    return text

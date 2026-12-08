"""Document text extraction utilities for PDF, DOCX, and TXT resume uploads."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Callable

from docx import Document
from pypdf import PdfReader
from werkzeug.datastructures import FileStorage

from app.agents.base import InvalidInputError

ALLOWED_RESUME_EXTENSIONS = {".pdf", ".docx", ".txt"}
MAX_RESUME_FILE_BYTES = 10 * 1024 * 1024  # 10 MB


def _extract_pdf_text(data: bytes) -> str:
    """Extract text content from PDF bytes."""
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise InvalidInputError("Encrypted PDF files are not supported.")
        pages = [page.extract_text() or "" for page in reader.pages]
    except InvalidInputError:
        raise
    except Exception as exc:
        raise InvalidInputError("Unable to read the uploaded PDF file.") from exc

    return "\n".join(part.strip() for part in pages if part and part.strip())


def _extract_docx_text(data: bytes) -> str:
    """Extract paragraph and table text content from DOCX bytes."""
    try:
        document = Document(io.BytesIO(data))
        parts: list[str] = [p.text.strip() for p in document.paragraphs if p.text and p.text.strip()]
        for table in document.tables:
            for row in table.rows:
                row_cells = [cell.text.strip() for cell in row.cells if cell.text and cell.text.strip()]
                if row_cells:
                    parts.append(" | ".join(row_cells))
    except Exception as exc:
        raise InvalidInputError("Unable to read the uploaded DOCX file.") from exc

    return "\n".join(parts)


def _extract_txt_text(data: bytes) -> str:
    """Decode plain-text resume bytes into UTF-8 text."""
    try:
        return data.decode("utf-8").strip()
    except UnicodeDecodeError:
        try:
            return data.decode("latin-1").strip()
        except UnicodeDecodeError as exc:
            raise InvalidInputError("Unable to decode the uploaded text file.") from exc


_EXTRACTORS: dict[str, Callable[[bytes], str]] = {
    ".pdf": _extract_pdf_text,
    ".docx": _extract_docx_text,
    ".txt": _extract_txt_text,
}


def extract_text_from_bytes(filename: str, data: bytes) -> str:
    """Extract plain text from uploaded resume bytes based on file extension.

    Args:
        filename: Original filename used to determine document type.
        data: Raw file bytes.

    Returns:
        Extracted non-empty resume text.

    Raises:
        InvalidInputError: If the file is missing, oversized, unsupported, unreadable, or empty.
    """
    if not isinstance(filename, str) or not filename.strip():
        raise InvalidInputError("Uploaded file must have a valid filename.")

    ext = Path(filename).suffix.lower()
    extractor = _EXTRACTORS.get(ext)
    if extractor is None:
        supported = ", ".join(sorted(ALLOWED_RESUME_EXTENSIONS))
        raise InvalidInputError(f"Unsupported file format '{ext or 'none'}'. Supported formats: {supported}.")

    if not data:
        raise InvalidInputError("Uploaded file is empty.")

    if len(data) > MAX_RESUME_FILE_BYTES:
        raise InvalidInputError("Uploaded file exceeds the 10 MB size limit.")

    extracted = extractor(data).strip()
    if not extracted:
        raise InvalidInputError(
            "No readable text could be extracted from the uploaded file."
        )

    return extracted


def extract_text_from_upload(file_storage: FileStorage) -> str:
    """Extract plain text from a Flask/Werkzeug FileStorage upload."""
    filename = file_storage.filename or ""
    data = file_storage.read()
    return extract_text_from_bytes(filename=filename, data=data)

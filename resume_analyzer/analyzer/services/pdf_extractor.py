"""Safe PDF text extraction powered by PyMuPDF.

This module deliberately avoids writing untrusted uploads to arbitrary paths,
validates PDF signatures and size limits, and returns structured error messages
instead of leaking raw tracebacks to end users.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import BinaryIO

import pymupdf

PDF_MAGIC_BYTES = b"%PDF-"
DEFAULT_MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
DEFAULT_MAX_PAGES = 25
MIN_USABLE_TEXT_CHARS = 20


class PDFExtractionError(Exception):
    """Raised when a PDF file cannot be safely validated or parsed."""


@dataclass(frozen=True)
class PDFExtractionResult:
    """Structured result returned after extracting text from a PDF."""

    text: str
    page_count: int
    char_count: int
    warnings: list[str]


def _read_stream_safely(file_obj: BinaryIO, max_size_bytes: int) -> bytes:
    """Read uploaded stream bytes while enforcing a maximum byte limit."""
    if hasattr(file_obj, "seek"):
        try:
            file_obj.seek(0)
        except OSError:
            pass

    data = file_obj.read(max_size_bytes + 1)

    if hasattr(file_obj, "seek"):
        try:
            file_obj.seek(0)
        except OSError:
            pass

    if not data:
        raise PDFExtractionError("The uploaded file is empty.")

    if len(data) > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        raise PDFExtractionError(
            f"The uploaded file exceeds the maximum allowed size of {max_mb:.0f} MB."
        )

    return data


def is_pdf_header_valid(raw_bytes: bytes) -> bool:
    """Return True if the file begins with a valid PDF signature."""
    # Allow small leading whitespace/BOM tolerance while staying strict.
    return PDF_MAGIC_BYTES in raw_bytes[:1024]


def extract_text_from_pdf(
    file_obj: BinaryIO,
    *,
    max_size_bytes: int = DEFAULT_MAX_FILE_SIZE_BYTES,
    max_pages: int = DEFAULT_MAX_PAGES,
) -> PDFExtractionResult:
    """Validate and extract readable plain text from a PDF binary stream.

    Args:
        file_obj: Open binary stream or Django UploadedFile.
        max_size_bytes: Maximum accepted file size in bytes.
        max_pages: Maximum number of pages processed to prevent abuse.

    Returns:
        PDFExtractionResult containing extracted text and metadata.

    Raises:
        PDFExtractionError: For empty, oversized, invalid, encrypted,
            corrupted, or image-only PDFs with no usable text.
    """
    raw_bytes = _read_stream_safely(file_obj, max_size_bytes=max_size_bytes)

    if not is_pdf_header_valid(raw_bytes):
        raise PDFExtractionError(
            "This file does not appear to be a valid PDF document."
        )

    warnings: list[str] = []

    try:
        doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
    except Exception as exc:  # pragma: no cover - defensive guard for PyMuPDF internals
        raise PDFExtractionError(
            "The PDF file appears to be corrupted or unreadable."
        ) from exc

    try:
        if doc.is_encrypted:
            # Attempt empty-password unlock only if allowed; otherwise reject clearly.
            unlocked = doc.authenticate("")
            if not unlocked:
                raise PDFExtractionError(
                    "This PDF is password-protected. Please upload an unlocked PDF."
                )

        page_count = doc.page_count
        if page_count == 0:
            raise PDFExtractionError("This PDF contains no pages.")

        pages_to_read = min(page_count, max_pages)
        if page_count > max_pages:
            warnings.append(
                f"Only the first {max_pages} of {page_count} pages were analyzed."
            )

        extracted_parts: list[str] = []
        for page_index in range(pages_to_read):
            try:
                page = doc.load_page(page_index)
                page_text = page.get_text("text") or ""
                if page_text.strip():
                    extracted_parts.append(page_text.strip())
            except Exception:
                warnings.append(f"Page {page_index + 1} could not be read cleanly.")

        full_text = "\n\n".join(extracted_parts).strip()
        cleaned_length = len(" ".join(full_text.split()))

        if cleaned_length < MIN_USABLE_TEXT_CHARS:
            raise PDFExtractionError(
                "No usable text was found in this PDF. It may be scanned or image-only. "
                "Please upload a text-based PDF exported from a document editor."
            )

        return PDFExtractionResult(
            text=full_text,
            page_count=page_count,
            char_count=cleaned_length,
            warnings=warnings,
        )
    finally:
        doc.close()

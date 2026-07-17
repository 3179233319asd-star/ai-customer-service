from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


PARSER_VERSION = "manual-parser-v1"


class DocumentParseError(Exception):
    """Raised when a document cannot be converted into usable text."""


@dataclass(frozen=True)
class ParsedDocument:
    """Text and metadata extracted from an uploaded document."""

    text: str
    parser_version: str
    metadata: dict[str, object]


class DocumentParser:
    """Manual parser boundary for supported knowledge document formats."""

    def parse(self, *, path: Path, file_type: str) -> ParsedDocument:
        """Parse a supported document into normalized text."""

        if file_type in {"txt", "md"}:
            text = self._parse_text(path)
            metadata: dict[str, object] = {"source_type": file_type}
        elif file_type == "pdf":
            text, page_count = self._parse_pdf(path)
            metadata = {"source_type": file_type, "page_count": page_count}
        else:
            raise DocumentParseError(f"Unsupported parser file type: {file_type}")

        normalized = self._normalize_text(text)
        if not normalized:
            raise DocumentParseError("Document does not contain extractable text.")
        return ParsedDocument(
            text=normalized,
            parser_version=PARSER_VERSION,
            metadata=metadata,
        )

    def _parse_text(self, path: Path) -> str:
        """Read UTF-8 text with a BOM-tolerant fallback."""

        try:
            return path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as exc:
            raise DocumentParseError("Text document must be valid UTF-8.") from exc

    def _parse_pdf(self, path: Path) -> tuple[str, int]:
        """Extract text from a PDF using pypdf."""

        try:
            from pypdf import PdfReader

            reader = PdfReader(str(path))
            page_text = [page.extract_text() or "" for page in reader.pages]
        except Exception as exc:
            raise DocumentParseError("PDF document could not be parsed.") from exc

        return "\n\n".join(page_text), len(page_text)

    def _normalize_text(self, text: str) -> str:
        """Normalize line endings and trim surrounding whitespace."""

        return text.replace("\r\n", "\n").replace("\r", "\n").strip()

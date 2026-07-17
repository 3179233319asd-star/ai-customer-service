from __future__ import annotations

import re
from dataclasses import dataclass
from hashlib import sha256


@dataclass(frozen=True)
class TextChunk:
    """A deterministic text chunk ready for embedding and citation."""

    chunk_index: int
    content: str
    content_hash: str
    token_count: int
    page_number: int | None = None
    section_title: str | None = None
    metadata: dict[str, object] | None = None


@dataclass(frozen=True)
class TextSection:
    """A logical source section used to preserve citation metadata."""

    title: str | None
    text: str


class TextChunker:
    """Deterministic character-window chunker with overlap."""

    def __init__(self, *, chunk_size: int, chunk_overlap: int) -> None:
        if chunk_size <= 0:
            raise ValueError("chunk_size must be positive.")
        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be less than chunk_size.")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk(
        self,
        *,
        text: str,
        file_type: str,
        source_metadata: dict[str, object] | None = None,
    ) -> list[TextChunk]:
        """Split text into stable chunks while preserving markdown headings."""

        sections = (
            self._split_markdown_sections(text)
            if file_type == "md"
            else [TextSection(title=None, text=text)]
        )
        chunks: list[TextChunk] = []
        for section in sections:
            for content in self._split_text(section.text):
                chunk_index = len(chunks)
                metadata = dict(source_metadata or {})
                metadata["file_type"] = file_type
                if section.title:
                    metadata["section_title"] = section.title
                chunks.append(
                    TextChunk(
                        chunk_index=chunk_index,
                        content=content,
                        content_hash=sha256(content.encode("utf-8")).hexdigest(),
                        token_count=len(content.split()),
                        section_title=section.title,
                        metadata=metadata,
                    )
                )
        return chunks

    def _split_markdown_sections(self, text: str) -> list[TextSection]:
        """Split markdown text into sections keyed by heading text."""

        sections: list[TextSection] = []
        current_title: str | None = None
        current_lines: list[str] = []

        for line in text.splitlines():
            heading = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
            if heading:
                if current_lines:
                    sections.append(
                        TextSection(
                            title=current_title,
                            text="\n".join(current_lines).strip(),
                        )
                    )
                current_title = heading.group(2).strip()
                current_lines = [current_title]
                continue
            current_lines.append(line)

        if current_lines:
            sections.append(
                TextSection(title=current_title, text="\n".join(current_lines).strip())
            )
        return [section for section in sections if section.text]

    def _split_text(self, text: str) -> list[str]:
        """Split one section into overlapping chunks."""

        normalized = re.sub(r"\n{3,}", "\n\n", text).strip()
        if not normalized:
            return []

        chunks: list[str] = []
        start = 0
        text_length = len(normalized)
        while start < text_length:
            end = min(start + self.chunk_size, text_length)
            if end < text_length:
                boundary = normalized.rfind(" ", start + 1, end)
                if boundary > start + max(20, self.chunk_size // 2):
                    end = boundary
            content = normalized[start:end].strip()
            if content:
                chunks.append(content)
            if end >= text_length:
                break
            start = max(end - self.chunk_overlap, start + 1)
        return chunks

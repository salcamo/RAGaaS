"""Text chunking strategies for document processing."""

import logging
from typing import Any

from langchain.text_splitter import RecursiveCharacterTextSplitter

logger = logging.getLogger(__name__)


class TextChunker:
    """Handles text chunking with various strategies."""

    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        separators: list[str] | None = None,
    ):
        """
        Initialize the chunker.

        Args:
            chunk_size: Maximum size of each chunk
            chunk_overlap: Number of characters to overlap between chunks
            separators: Custom separators for chunking
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

        # Default separators that work well for most documents
        self.separators = separators or [
            "\n\n",  # Paragraphs
            "\n",  # Lines
            ". ",  # Sentences
            ", ",  # Clauses
            " ",  # Words
            "",  # Characters
        ]

        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=self.separators,
            length_function=len,
        )

    def chunk_text(
        self, text: str, metadata: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        """
        Chunk text into smaller pieces.

        Args:
            text: Text to chunk
            metadata: Base metadata to include with each chunk

        Returns:
            List of chunks with metadata
        """
        if not text.strip():
            logger.warning("Empty text provided for chunking")
            return []

        metadata = metadata or {}

        try:
            # Split text into chunks
            chunks = self.splitter.split_text(text)

            # Add metadata to each chunk
            result = []
            for i, chunk in enumerate(chunks):
                chunk_metadata = {
                    **metadata,
                    "chunk_index": i,
                    "chunk_count": len(chunks),
                    "chunk_size": len(chunk),
                }
                result.append({"content": chunk, "metadata": chunk_metadata})

            logger.info(f"Chunked text into {len(chunks)} pieces")
            return result

        except Exception as e:
            logger.error(f"Error chunking text: {e}")
            raise


class SemanticChunker:
    """
    Semantic-based chunking (placeholder for future implementation).

    This would use embeddings to chunk text based on semantic similarity
    rather than just character count.
    """

    def __init__(self, min_chunk_size: int = 500, max_chunk_size: int = 2000):
        """Initialize semantic chunker."""
        self.min_chunk_size = min_chunk_size
        self.max_chunk_size = max_chunk_size

    async def chunk_text(
        self, text: str, metadata: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        """
        Chunk text semantically.

        TODO: Implement semantic chunking using embeddings
        For now, falls back to character-based chunking
        """
        logger.warning("Semantic chunking not yet implemented, using character-based")
        chunker = TextChunker(chunk_size=self.max_chunk_size)
        return chunker.chunk_text(text, metadata)


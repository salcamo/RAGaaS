"""Tests for document ingestion pipeline."""

import pytest

from src.ingestion.chunking import TextChunker
from src.ingestion.pipeline import DocumentIngestionPipeline


class TestTextChunker:
    """Test text chunking functionality."""

    def test_chunk_text_basic(self):
        """Test basic text chunking."""
        chunker = TextChunker(chunk_size=50, chunk_overlap=10)

        text = "This is a test. " * 10  # ~160 chars
        chunks = chunker.chunk_text(text)

        assert len(chunks) > 1
        assert all("content" in chunk for chunk in chunks)
        assert all("metadata" in chunk for chunk in chunks)

    def test_chunk_text_with_metadata(self):
        """Test chunking with metadata."""
        chunker = TextChunker(chunk_size=100, chunk_overlap=20)

        text = "Test content " * 20
        metadata = {"filename": "test.txt", "doc_type": "text"}

        chunks = chunker.chunk_text(text, metadata=metadata)

        assert all(chunk["metadata"]["filename"] == "test.txt" for chunk in chunks)
        assert all("chunk_index" in chunk["metadata"] for chunk in chunks)

    def test_empty_text(self):
        """Test handling of empty text."""
        chunker = TextChunker()
        chunks = chunker.chunk_text("")

        assert len(chunks) == 0


class TestDocumentIngestionPipeline:
    """Test document ingestion pipeline."""

    def test_get_loader_pdf(self, tmp_path):
        """Test getting PDF loader."""
        pipeline = DocumentIngestionPipeline()

        pdf_path = tmp_path / "test.pdf"
        pdf_path.touch()

        loader = pipeline.get_loader(pdf_path)

        assert loader is not None
        assert loader.file_path == pdf_path

    def test_get_loader_unsupported(self, tmp_path):
        """Test unsupported file type."""
        pipeline = DocumentIngestionPipeline()

        unsupported = tmp_path / "test.xyz"
        unsupported.touch()

        with pytest.raises(ValueError, match="Unsupported file type"):
            pipeline.get_loader(unsupported)

    def test_validate_file_exists(self, tmp_path):
        """Test file existence validation."""
        pipeline = DocumentIngestionPipeline()

        # Non-existent file
        non_existent = tmp_path / "missing.pdf"
        is_valid, error = pipeline.validate_file(non_existent)

        assert not is_valid
        assert "does not exist" in error

    def test_validate_file_size(self, tmp_path):
        """Test file size validation."""
        pipeline = DocumentIngestionPipeline()

        # Empty file
        empty_file = tmp_path / "empty.pdf"
        empty_file.touch()

        is_valid, error = pipeline.validate_file(empty_file)

        assert not is_valid
        assert "empty" in error.lower()


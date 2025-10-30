"""Document ingestion pipeline orchestration."""

import logging
from pathlib import Path
from typing import Any

from src.config import get_settings
from src.ingestion.base import Document, DocumentLoader
from src.ingestion.chunking import TextChunker
from src.ingestion.docx_loader import DOCXLoader
from src.ingestion.html_loader import HTMLLoader, PlainTextLoader
from src.ingestion.pdf_loader import PDFLoader

logger = logging.getLogger(__name__)
settings = get_settings()


class DocumentIngestionPipeline:
    """Orchestrates the document ingestion process."""

    # Map file extensions to loader classes
    LOADERS = {
        ".pdf": PDFLoader,
        ".docx": DOCXLoader,
        ".doc": DOCXLoader,
        ".html": HTMLLoader,
        ".htm": HTMLLoader,
        ".txt": PlainTextLoader,
        ".md": PlainTextLoader,
    }

    def __init__(
        self,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
    ):
        """
        Initialize the ingestion pipeline.

        Args:
            chunk_size: Size of text chunks (uses config default if None)
            chunk_overlap: Overlap between chunks (uses config default if None)
        """
        self.chunk_size = chunk_size or settings.chunk_size
        self.chunk_overlap = chunk_overlap or settings.chunk_overlap
        self.chunker = TextChunker(
            chunk_size=self.chunk_size, chunk_overlap=self.chunk_overlap
        )

    def get_loader(self, file_path: Path) -> DocumentLoader:
        """
        Get the appropriate loader for a file.

        Args:
            file_path: Path to the file

        Returns:
            Appropriate DocumentLoader instance

        Raises:
            ValueError: If file type is not supported
        """
        extension = file_path.suffix.lower()

        if extension not in self.LOADERS:
            raise ValueError(
                f"Unsupported file type: {extension}. "
                f"Supported types: {', '.join(self.LOADERS.keys())}"
            )

        loader_class = self.LOADERS[extension]
        return loader_class(file_path)

    async def process_document(
        self,
        file_path: Path,
        additional_metadata: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Process a document end-to-end: load, chunk, and prepare for embedding.

        Args:
            file_path: Path to the document
            additional_metadata: Extra metadata to include with each chunk

        Returns:
            List of chunks with metadata ready for embedding
        """
        logger.info(f"Processing document: {file_path.name}")

        try:
            # Load document
            loader = self.get_loader(file_path)
            documents = await loader.load()

            if not documents:
                logger.warning(f"No content extracted from {file_path.name}")
                return []

            # Process each document (pages/sections)
            all_chunks = []

            for doc in documents:
                # Merge document metadata with additional metadata
                base_metadata = {
                    **doc.metadata,
                    **(additional_metadata or {}),
                }

                # Chunk the document
                chunks = self.chunker.chunk_text(
                    text=doc.content, metadata=base_metadata
                )

                all_chunks.extend(chunks)

            logger.info(
                f"Successfully processed {file_path.name}: "
                f"{len(documents)} documents -> {len(all_chunks)} chunks"
            )

            return all_chunks

        except Exception as e:
            logger.error(f"Error processing document {file_path.name}: {e}")
            raise

    def validate_file(self, file_path: Path) -> tuple[bool, str]:
        """
        Validate a file before processing.

        Args:
            file_path: Path to the file

        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check if file exists
        if not file_path.exists():
            return False, "File does not exist"

        # Check file size
        file_size = file_path.stat().st_size
        if file_size == 0:
            return False, "File is empty"

        if file_size > settings.max_upload_size_bytes:
            return (
                False,
                f"File too large ({file_size} bytes). "
                f"Maximum allowed: {settings.max_upload_size_bytes} bytes",
            )

        # Check file extension
        extension = file_path.suffix.lower().lstrip(".")
        if extension not in settings.allowed_extensions_list:
            return (
                False,
                f"File type '.{extension}' not allowed. "
                f"Allowed types: {', '.join(settings.allowed_extensions_list)}",
            )

        # Try to load with appropriate loader
        try:
            loader = self.get_loader(file_path)
            if not loader.validate():
                return False, "File validation failed - file may be corrupted"
        except ValueError as e:
            return False, str(e)
        except Exception as e:
            return False, f"Validation error: {str(e)}"

        return True, ""

    async def process_multiple_documents(
        self,
        file_paths: list[Path],
        additional_metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Process multiple documents.

        Args:
            file_paths: List of file paths to process
            additional_metadata: Metadata to add to all chunks

        Returns:
            Dictionary with results and statistics
        """
        results = {
            "total_files": len(file_paths),
            "successful": 0,
            "failed": 0,
            "total_chunks": 0,
            "files": [],
        }

        for file_path in file_paths:
            try:
                chunks = await self.process_document(file_path, additional_metadata)

                results["successful"] += 1
                results["total_chunks"] += len(chunks)
                results["files"].append(
                    {
                        "filename": file_path.name,
                        "status": "success",
                        "chunks": len(chunks),
                    }
                )

            except Exception as e:
                logger.error(f"Failed to process {file_path.name}: {e}")
                results["failed"] += 1
                results["files"].append(
                    {
                        "filename": file_path.name,
                        "status": "failed",
                        "error": str(e),
                    }
                )

        logger.info(
            f"Batch processing complete: {results['successful']}/{results['total_files']} successful"
        )

        return results


"""PDF document loader."""

import logging
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from src.ingestion.base import Document, DocumentLoader

logger = logging.getLogger(__name__)


class PDFLoader(DocumentLoader):
    """Loads and processes PDF documents."""

    def __init__(self, file_path: Path):
        """Initialize PDF loader."""
        super().__init__(file_path)
        self.reader = None

    def validate(self) -> bool:
        """Validate the PDF can be read."""
        try:
            reader = PdfReader(str(self.file_path))
            return len(reader.pages) > 0
        except Exception as e:
            logger.error(f"PDF validation failed: {e}")
            return False

    async def load(self) -> list[Document]:
        """
        Load PDF and extract text with metadata.

        Returns:
            List of Document objects, one per page
        """
        if not self.validate():
            raise ValueError(f"Invalid PDF file: {self.file_path}")

        try:
            reader = PdfReader(str(self.file_path))
            documents = []

            # Extract metadata from PDF
            pdf_metadata = self._extract_pdf_metadata(reader)

            # Process each page
            for page_num, page in enumerate(reader.pages):
                text = page.extract_text()

                if not text.strip():
                    logger.warning(f"Page {page_num + 1} is empty, skipping")
                    continue

                # Create document with metadata
                metadata = {
                    **pdf_metadata,
                    **self.get_file_metadata(),
                    "page_number": page_num + 1,
                    "total_pages": len(reader.pages),
                    "document_type": "pdf",
                }

                documents.append(Document(content=text, metadata=metadata))

            logger.info(
                f"Loaded {len(documents)} pages from PDF: {self.file_path.name}"
            )
            return documents

        except Exception as e:
            logger.error(f"Error loading PDF {self.file_path}: {e}")
            raise

    def _extract_pdf_metadata(self, reader: PdfReader) -> dict[str, Any]:
        """Extract metadata from PDF."""
        metadata = {}

        if reader.metadata:
            # Common PDF metadata fields
            fields = {
                "/Title": "title",
                "/Author": "author",
                "/Subject": "subject",
                "/Creator": "creator",
                "/Producer": "producer",
                "/CreationDate": "creation_date",
                "/ModDate": "modification_date",
            }

            for pdf_key, our_key in fields.items():
                if pdf_key in reader.metadata:
                    value = reader.metadata[pdf_key]
                    if value:
                        metadata[our_key] = str(value)

        return metadata


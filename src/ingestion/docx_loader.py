"""DOCX document loader."""

import logging
from pathlib import Path
from typing import Any

from docx import Document as DocxDocument

from src.ingestion.base import Document, DocumentLoader

logger = logging.getLogger(__name__)


class DOCXLoader(DocumentLoader):
    """Loads and processes DOCX documents."""

    def __init__(self, file_path: Path):
        """Initialize DOCX loader."""
        super().__init__(file_path)

    def validate(self) -> bool:
        """Validate the DOCX can be read."""
        try:
            DocxDocument(str(self.file_path))
            return True
        except Exception as e:
            logger.error(f"DOCX validation failed: {e}")
            return False

    async def load(self) -> list[Document]:
        """
        Load DOCX and extract text with metadata.

        Returns:
            List of Document objects (single document with full text)
        """
        if not self.validate():
            raise ValueError(f"Invalid DOCX file: {self.file_path}")

        try:
            doc = DocxDocument(str(self.file_path))

            # Extract all paragraphs
            paragraphs = []
            for para in doc.paragraphs:
                text = para.text.strip()
                if text:
                    paragraphs.append(text)

            # Extract text from tables
            table_text = self._extract_table_text(doc)
            if table_text:
                paragraphs.extend(table_text)

            if not paragraphs:
                logger.warning(f"No text extracted from DOCX: {self.file_path.name}")
                return []

            # Combine all text
            full_text = "\n\n".join(paragraphs)

            # Extract metadata
            docx_metadata = self._extract_docx_metadata(doc)

            metadata = {
                **docx_metadata,
                **self.get_file_metadata(),
                "paragraph_count": len(paragraphs),
                "document_type": "docx",
            }

            document = Document(content=full_text, metadata=metadata)

            logger.info(
                f"Loaded DOCX with {len(paragraphs)} paragraphs: {self.file_path.name}"
            )
            return [document]

        except Exception as e:
            logger.error(f"Error loading DOCX {self.file_path}: {e}")
            raise

    def _extract_table_text(self, doc: DocxDocument) -> list[str]:
        """Extract text from tables in the document."""
        table_texts = []

        for table in doc.tables:
            table_data = []
            for row in table.rows:
                row_data = []
                for cell in row.cells:
                    text = cell.text.strip()
                    if text:
                        row_data.append(text)
                if row_data:
                    table_data.append(" | ".join(row_data))

            if table_data:
                table_texts.append("\n".join(table_data))

        return table_texts

    def _extract_docx_metadata(self, doc: DocxDocument) -> dict[str, Any]:
        """Extract metadata from DOCX core properties."""
        metadata = {}

        if doc.core_properties:
            props = doc.core_properties

            # Map DOCX properties to our metadata
            fields = {
                "title": props.title,
                "author": props.author,
                "subject": props.subject,
                "keywords": props.keywords,
                "comments": props.comments,
                "category": props.category,
                "created": props.created,
                "modified": props.modified,
                "last_modified_by": props.last_modified_by,
            }

            for key, value in fields.items():
                if value:
                    # Convert datetime to string
                    metadata[key] = (
                        str(value) if hasattr(value, "isoformat") else value
                    )

        return metadata


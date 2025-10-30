"""HTML document loader."""

import logging
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

from src.ingestion.base import Document, DocumentLoader

logger = logging.getLogger(__name__)


class HTMLLoader(DocumentLoader):
    """Loads and processes HTML documents."""

    def __init__(self, file_path: Path):
        """Initialize HTML loader."""
        super().__init__(file_path)

    def validate(self) -> bool:
        """Validate the HTML can be parsed."""
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                content = f.read()
                BeautifulSoup(content, "lxml")
            return True
        except Exception as e:
            logger.error(f"HTML validation failed: {e}")
            return False

    async def load(self) -> list[Document]:
        """
        Load HTML and extract text with metadata.

        Returns:
            List of Document objects (single document with extracted text)
        """
        if not self.validate():
            raise ValueError(f"Invalid HTML file: {self.file_path}")

        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                content = f.read()

            soup = BeautifulSoup(content, "lxml")

            # Remove script and style elements
            for script in soup(["script", "style", "noscript"]):
                script.decompose()

            # Extract text
            text = soup.get_text(separator="\n", strip=True)

            if not text.strip():
                logger.warning(f"No text extracted from HTML: {self.file_path.name}")
                return []

            # Extract metadata from HTML
            html_metadata = self._extract_html_metadata(soup)

            metadata = {
                **html_metadata,
                **self.get_file_metadata(),
                "document_type": "html",
            }

            document = Document(content=text, metadata=metadata)

            logger.info(f"Loaded HTML document: {self.file_path.name}")
            return [document]

        except Exception as e:
            logger.error(f"Error loading HTML {self.file_path}: {e}")
            raise

    def _extract_html_metadata(self, soup: BeautifulSoup) -> dict[str, Any]:
        """Extract metadata from HTML head tags."""
        metadata = {}

        # Extract title
        if soup.title:
            metadata["title"] = soup.title.string

        # Extract meta tags
        meta_tags = {
            "description": ["name", "description"],
            "keywords": ["name", "keywords"],
            "author": ["name", "author"],
            "og_title": ["property", "og:title"],
            "og_description": ["property", "og:description"],
        }

        for key, (attr, value) in meta_tags.items():
            meta = soup.find("meta", attrs={attr: value})
            if meta and meta.get("content"):
                metadata[key] = meta.get("content")

        # Extract headings structure
        headings = []
        for heading in soup.find_all(["h1", "h2", "h3"]):
            if heading.string:
                headings.append(f"{heading.name}: {heading.string.strip()}")

        if headings:
            metadata["headings"] = headings[:10]  # Limit to first 10

        return metadata


class PlainTextLoader(DocumentLoader):
    """Loads plain text and markdown files."""

    def __init__(self, file_path: Path):
        """Initialize text loader."""
        super().__init__(file_path)

    def validate(self) -> bool:
        """Validate the file can be read as text."""
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                f.read()
            return True
        except Exception as e:
            logger.error(f"Text file validation failed: {e}")
            return False

    async def load(self) -> list[Document]:
        """
        Load plain text file.

        Returns:
            List with single Document object
        """
        if not self.validate():
            raise ValueError(f"Invalid text file: {self.file_path}")

        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                content = f.read()

            if not content.strip():
                logger.warning(f"Empty text file: {self.file_path.name}")
                return []

            metadata = {
                **self.get_file_metadata(),
                "document_type": (
                    "markdown" if self.file_path.suffix.lower() == ".md" else "text"
                ),
                "line_count": len(content.splitlines()),
            }

            document = Document(content=content, metadata=metadata)

            logger.info(f"Loaded text document: {self.file_path.name}")
            return [document]

        except Exception as e:
            logger.error(f"Error loading text file {self.file_path}: {e}")
            raise


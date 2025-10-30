"""Base document loader interface."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from pydantic import BaseModel


class Document(BaseModel):
    """Represents a document chunk with metadata."""

    content: str
    metadata: dict[str, Any]


class DocumentLoader(ABC):
    """Abstract base class for document loaders."""

    def __init__(self, file_path: Path):
        """Initialize the loader with a file path."""
        self.file_path = file_path

    @abstractmethod
    async def load(self) -> list[Document]:
        """
        Load and process the document.

        Returns:
            List of Document objects with content and metadata
        """
        pass

    @abstractmethod
    def validate(self) -> bool:
        """
        Validate the document can be processed.

        Returns:
            True if valid, False otherwise
        """
        pass

    def get_file_metadata(self) -> dict[str, Any]:
        """Get basic file metadata."""
        stats = self.file_path.stat()
        return {
            "filename": self.file_path.name,
            "file_size_bytes": stats.st_size,
            "file_extension": self.file_path.suffix.lower().lstrip("."),
            "file_path": str(self.file_path),
        }


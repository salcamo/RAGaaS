"""Initialize Weaviate database schema."""

import asyncio
import logging
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import get_settings
from src.vector_store.weaviate_client import WeaviateClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main():
    """Initialize Weaviate schema."""
    settings = get_settings()

    logger.info(f"Connecting to Weaviate at {settings.weaviate_url}")

    client = WeaviateClient()

    try:
        await client.connect()
        logger.info("Connected successfully")

        # Create collection with default dimensions
        await client.ensure_collection(embedding_dimensions=1536)
        logger.info("Schema initialized successfully")

        # Get stats
        stats = await client.get_collection_stats()
        logger.info(f"Collection stats: {stats}")

    except Exception as e:
        logger.error(f"Error initializing schema: {e}")
        raise
    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())


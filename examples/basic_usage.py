"""Basic usage example for RAGaaS API."""

import asyncio

import httpx


class RAGaaSClient:
    """Simple client for RAGaaS API."""

    def __init__(self, base_url: str = "http://localhost:8000"):
        """Initialize client."""
        self.base_url = base_url
        self.client = httpx.AsyncClient(timeout=60.0)

    async def upload_document(
        self,
        file_path: str,
        project_id: str | None = None,
        embedding_provider: str = "openai",
    ) -> dict:
        """
        Upload a document.

        Args:
            file_path: Path to document file
            project_id: Optional project identifier
            embedding_provider: Embedding provider to use

        Returns:
            Upload response
        """
        with open(file_path, "rb") as f:
            files = {"file": f}
            data = {"embedding_provider": embedding_provider}

            if project_id:
                data["project_id"] = project_id

            response = await self.client.post(
                f"{self.base_url}/api/v1/documents/upload", files=files, data=data
            )
            response.raise_for_status()
            return response.json()

    async def query(
        self,
        query: str,
        top_k: int = 5,
        similarity_threshold: float = 0.7,
        project_id: str | None = None,
    ) -> dict:
        """
        Query documents.

        Args:
            query: Query text
            top_k: Number of results
            similarity_threshold: Minimum similarity
            project_id: Optional project filter

        Returns:
            Query response with answer and sources
        """
        payload = {
            "query": query,
            "top_k": top_k,
            "similarity_threshold": similarity_threshold,
            "use_cache": True,
            "stream": False,
        }

        if project_id:
            payload["project_id"] = project_id

        response = await self.client.post(
            f"{self.base_url}/api/v1/query", json=payload
        )
        response.raise_for_status()
        return response.json()

    async def search(
        self,
        query: str,
        top_k: int = 5,
        similarity_threshold: float = 0.7,
    ) -> dict:
        """
        Search documents without generation.

        Args:
            query: Search query
            top_k: Number of results
            similarity_threshold: Minimum similarity

        Returns:
            Search results
        """
        response = await self.client.get(
            f"{self.base_url}/api/v1/search",
            params={
                "query": query,
                "top_k": top_k,
                "similarity_threshold": similarity_threshold,
            },
        )
        response.raise_for_status()
        return response.json()

    async def close(self):
        """Close client."""
        await self.client.aclose()


async def main():
    """Example usage."""
    client = RAGaaSClient(base_url="http://localhost:8000")

    try:
        # 1. Upload a document
        print("Uploading document...")
        upload_response = await client.upload_document(
            file_path="path/to/your/document.pdf",
            project_id="demo-project",
            embedding_provider="openai",
        )
        print(f"✓ Upload complete: {upload_response['chunk_count']} chunks created")
        print(f"  Document ID: {upload_response['document_id']}")

        # 2. Query the documents
        print("\nQuerying documents...")
        query_response = await client.query(
            query="What is the main topic of the document?",
            top_k=3,
            project_id="demo-project",
        )

        print(f"\n{'='*60}")
        print(f"Question: {query_response['query']}")
        print(f"{'='*60}")
        print(f"\nAnswer: {query_response['answer']}")
        print(f"\nSources ({len(query_response['sources'])} documents):")

        for i, source in enumerate(query_response['sources'], 1):
            print(f"\n  [{i}] Score: {source['similarity_score']:.2f}")
            print(f"      {source['content'][:200]}...")

        print(f"\nMetadata:")
        print(f"  Latency: {query_response['latency_ms']:.2f}ms")
        print(f"  Cached: {query_response['cached']}")
        if query_response.get('token_count'):
            print(f"  Tokens: {query_response['token_count']}")

        # 3. Search without generation
        print("\n\nSearching documents (no generation)...")
        search_response = await client.search(
            query="What are the key findings?", top_k=2
        )

        print(f"Found {search_response['count']} relevant documents")
        for i, doc in enumerate(search_response['documents'], 1):
            print(f"\n  [{i}] Score: {doc['similarity_score']:.2f}")
            print(f"      {doc['content'][:150]}...")

    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())


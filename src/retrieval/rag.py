"""RAG (Retrieval-Augmented Generation) chain implementation."""

import logging
import time
from collections.abc import AsyncIterator
from typing import Any

from langchain.prompts import ChatPromptTemplate
from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI

from src.config import get_settings
from src.retrieval.retriever import SemanticRetriever

logger = logging.getLogger(__name__)
settings = get_settings()


class RAGChain:
    """Implements the RAG chain: retrieve + generate."""

    # Default RAG prompt template
    DEFAULT_PROMPT = """You are a helpful assistant answering questions based on provided context.

Use the following pieces of context to answer the question at the end.
If you don't know the answer or the context doesn't contain relevant information, say so - don't make up information.

Context:
{context}

Question: {question}

Provide a clear, accurate answer based on the context above:"""

    def __init__(
        self,
        retriever: SemanticRetriever,
        llm_provider: str | None = None,
        prompt_template: str | None = None,
    ):
        """
        Initialize RAG chain.

        Args:
            retriever: Retriever instance
            llm_provider: LLM provider (openai or anthropic)
            prompt_template: Custom prompt template (uses default if None)
        """
        self.retriever = retriever
        self.llm_provider = llm_provider or settings.default_llm_provider
        self.prompt_template = prompt_template or self.DEFAULT_PROMPT

        # Initialize LLM
        self.llm = self._get_llm()

        # Create prompt
        self.prompt = ChatPromptTemplate.from_template(self.prompt_template)

        logger.info(f"Initialized RAG chain with {self.llm_provider} LLM")

    def _get_llm(self):
        """Get the appropriate LLM."""
        if self.llm_provider == "openai":
            return ChatOpenAI(
                model=settings.openai_model,
                temperature=settings.llm_temperature,
                max_tokens=settings.llm_max_tokens,
                api_key=settings.openai_api_key,
            )
        elif self.llm_provider == "anthropic":
            return ChatAnthropic(
                model=settings.anthropic_model,
                temperature=settings.llm_temperature,
                max_tokens=settings.llm_max_tokens,
                api_key=settings.anthropic_api_key,
            )
        else:
            raise ValueError(f"Unknown LLM provider: {self.llm_provider}")

    async def generate(
        self,
        query: str,
        top_k: int = 5,
        similarity_threshold: float = 0.7,
        filters: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Generate answer using RAG.

        Args:
            query: User query
            top_k: Number of documents to retrieve
            similarity_threshold: Minimum similarity for retrieval
            filters: Optional filters for retrieval

        Returns:
            Dictionary with answer, sources, and metadata
        """
        start_time = time.time()

        try:
            # Retrieve relevant documents
            documents = await self.retriever.retrieve(
                query=query,
                top_k=top_k,
                similarity_threshold=similarity_threshold,
                filters=filters,
            )

            if not documents:
                logger.warning(f"No relevant documents found for query: {query}")
                return {
                    "answer": "I couldn't find any relevant information to answer your question.",
                    "sources": [],
                    "cached": False,
                    "latency_ms": (time.time() - start_time) * 1000,
                }

            # Format context
            context = self._format_context(documents)

            # Generate answer
            formatted_prompt = self.prompt.format(context=context, question=query)

            response = await self.llm.ainvoke(formatted_prompt)
            answer = response.content

            # Calculate latency
            latency_ms = (time.time() - start_time) * 1000

            # Format sources
            sources = [
                {
                    "content": doc["content"][:500],  # Truncate for response
                    "metadata": doc["metadata"],
                    "similarity_score": doc["similarity_score"],
                }
                for doc in documents
            ]

            logger.info(f"Generated answer in {latency_ms:.2f}ms with {len(sources)} sources")

            return {
                "answer": answer,
                "sources": sources,
                "cached": False,
                "latency_ms": latency_ms,
                "token_count": getattr(response, "usage_metadata", {}).get("total_tokens"),
            }

        except Exception as e:
            logger.error(f"Error generating RAG response: {e}")
            raise

    async def generate_stream(
        self,
        query: str,
        top_k: int = 5,
        similarity_threshold: float = 0.7,
        filters: dict[str, Any] | None = None,
    ) -> AsyncIterator[str]:
        """
        Stream RAG answer generation.

        Args:
            query: User query
            top_k: Number of documents to retrieve
            similarity_threshold: Minimum similarity for retrieval
            filters: Optional filters for retrieval

        Yields:
            Answer chunks as they're generated
        """
        try:
            # Retrieve documents
            documents = await self.retriever.retrieve(
                query=query,
                top_k=top_k,
                similarity_threshold=similarity_threshold,
                filters=filters,
            )

            if not documents:
                yield "I couldn't find any relevant information to answer your question."
                return

            # Format context and prompt
            context = self._format_context(documents)
            formatted_prompt = self.prompt.format(context=context, question=query)

            # Stream response
            async for chunk in self.llm.astream(formatted_prompt):
                if hasattr(chunk, "content"):
                    yield chunk.content

        except Exception as e:
            logger.error(f"Error streaming RAG response: {e}")
            yield f"Error generating response: {str(e)}"

    def _format_context(self, documents: list[dict[str, Any]]) -> str:
        """
        Format retrieved documents into context string.

        Args:
            documents: List of retrieved documents

        Returns:
            Formatted context string
        """
        context_parts = []

        for i, doc in enumerate(documents, 1):
            # Format each document
            content = doc["content"]
            metadata = doc["metadata"]

            # Add source information
            source_info = f"[Source {i}"
            if "filename" in metadata:
                source_info += f" - {metadata['filename']}"
            if "page_number" in metadata:
                source_info += f", Page {metadata['page_number']}"
            source_info += "]"

            context_parts.append(f"{source_info}\n{content}\n")

        return "\n---\n".join(context_parts)

    def update_prompt(self, new_template: str) -> None:
        """
        Update the prompt template.

        Args:
            new_template: New prompt template string
        """
        self.prompt_template = new_template
        self.prompt = ChatPromptTemplate.from_template(new_template)
        logger.info("Updated RAG prompt template")

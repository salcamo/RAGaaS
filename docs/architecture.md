# RAGaaS Architecture

## System Overview

RAGaaS is a production-ready Retrieval-Augmented Generation system designed for scalability, observability, and multi-cloud deployment.

```
┌─────────────────────────────────────────────────────────────┐
│                         Client Layer                          │
│         (Web App, CLI, API Clients, cURL, Postman)           │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      API Gateway Layer                        │
│   ┌──────────────────────────────────────────────────┐      │
│   │  FastAPI Application (Port 8000)                  │      │
│   │  - OpenAPI/Swagger Documentation                  │      │
│   │  - Request Validation (Pydantic)                  │      │
│   │  - Rate Limiting & Authentication                 │      │
│   │  - CORS Middleware                                │      │
│   └──────────────────────────────────────────────────┘      │
└─────────────────────────────────────────────────────────────┘
                              │
            ┌─────────────────┼─────────────────┐
            ▼                 ▼                 ▼
     ┌────────────┐    ┌────────────┐   ┌────────────┐
     │ Ingestion  │    │   Query    │   │   Health   │
     │  Routes    │    │   Routes   │   │   Routes   │
     └────────────┘    └────────────┘   └────────────┘
            │                 │
            ▼                 ▼
┌─────────────────────────────────────────────────────────────┐
│                     Business Logic Layer                      │
│                                                               │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  Document Ingestion Pipeline                          │   │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐             │   │
│  │  │   PDF   │  │  DOCX   │  │  HTML   │             │   │
│  │  │ Loader  │  │ Loader  │  │ Loader  │             │   │
│  │  └─────────┘  └─────────┘  └─────────┘             │   │
│  │          │           │           │                    │   │
│  │          └───────────┴───────────┘                    │   │
│  │                     │                                 │   │
│  │              ┌──────▼──────┐                         │   │
│  │              │   Chunking   │                         │   │
│  │              │  (LangChain) │                         │   │
│  │              └──────┬──────┘                         │   │
│  └─────────────────────┘──────────────────────────────┘   │
│                        │                                    │
│  ┌─────────────────────▼──────────────────────────────┐   │
│  │  Embedding Service                                  │   │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐         │   │
│  │  │  OpenAI  │  │  Cohere  │  │  Local   │         │   │
│  │  │ Embedder │  │ Embedder │  │ Embedder │         │   │
│  │  └──────────┘  └──────────┘  └──────────┘         │   │
│  └───────────────────────────────────────────────────┘   │
│                        │                                    │
│  ┌─────────────────────▼──────────────────────────────┐   │
│  │  RAG Chain                                          │   │
│  │  ┌───────────┐  ┌───────────┐  ┌───────────┐      │   │
│  │  │ Retriever │→ │ Reranker  │→ │ Generator │      │   │
│  │  │ (Search)  │  │ (Optional)│  │   (LLM)   │      │   │
│  │  └───────────┘  └───────────┘  └───────────┘      │   │
│  └──────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
                              │
            ┌─────────────────┼─────────────────┐
            ▼                 ▼                 ▼
┌────────────────┐  ┌────────────────┐  ┌────────────────┐
│  Vector Store  │  │     Cache      │  │   Monitoring   │
│   (Weaviate)   │  │    (Redis)     │  │  (LangSmith)   │
│                │  │                │  │                │
│ - Collections  │  │ - Semantic     │  │ - Tracing      │
│ - HNSW Index   │  │   Cache        │  │ - Metrics      │
│ - Metadata     │  │ - Embeddings   │  │ - Feedback     │
│                │  │   Cache        │  │                │
└────────────────┘  └────────────────┘  └────────────────┘
```

## Component Details

### 1. API Gateway Layer

**Technology**: FastAPI
**Responsibilities:**
- Request routing and validation
- Authentication (JWT tokens)
- Rate limiting (per user/IP)
- CORS handling
- OpenAPI documentation
- Error handling and logging

**Key Files:**
- `src/main.py` - Application entry point
- `src/api/middleware.py` - Auth & rate limiting
- `src/api/routes/` - Endpoint definitions

### 2. Document Ingestion Pipeline

**Flow:**
```
Upload → Validate → Load → Chunk → Embed → Store
```

**Components:**
- **Loaders**: Extract text from PDF, DOCX, HTML
- **Chunker**: Split text into semantic chunks (RecursiveCharacterTextSplitter)
- **Batch Embedder**: Generate embeddings efficiently with concurrency control
- **Uploader**: Store chunks with vectors in Weaviate

**Configuration:**
- Chunk size: 1000 characters
- Chunk overlap: 200 characters
- Batch size: 100 chunks
- Max concurrency: 5 requests

### 3. RAG Chain

**Flow:**
```
Query → Embed → Retrieve → [Rerank] → Generate → Format
```

**Components:**
- **Retriever**: Semantic search using vector similarity (cosine)
- **Reranker** (optional): Re-score results for better relevance
- **Generator**: LLM-based answer generation with context
- **Formatter**: Structure response with sources and metadata

**Prompt Template:**
```
You are a helpful assistant answering questions based on provided context.

Context:
{context}

Question: {question}

Provide a clear, accurate answer based on the context above.
```

### 4. Vector Store (Weaviate)

**Schema:**
```
Collection: Document
├── content (TEXT) - Main text content
├── filename (TEXT) - Source filename
├── document_type (TEXT) - File type
├── chunk_index (INT) - Position in document
├── page_number (INT) - PDF page number
├── project_id (TEXT) - Multi-tenancy identifier
├── user_id (TEXT) - User identifier
├── embedding_model (TEXT) - Model used
└── metadata_json (TEXT) - Additional metadata
```

**Index:** HNSW (Hierarchical Navigable Small World)
- Distance metric: Cosine similarity
- ef_construction: 128
- max_connections: 64

### 5. Caching Layer (Redis)

**Two Cache Types:**

1. **Semantic Cache** (Query Results)
   - Key: `rag:cache:{query_hash}`
   - TTL: 1 hour (configurable)
   - Stores complete RAG responses
   - Future: Semantic similarity-based matching

2. **Embeddings Cache** (Vector Cache)
   - Key: `emb:{model}:{text_hash}`
   - TTL: 24 hours
   - Stores embedding vectors
   - Reduces API costs

### 6. Monitoring (LangSmith)

**Tracked Metrics:**
- Request latency (P50, P95, P99)
- Token usage per request
- Cost per request
- Cache hit rate
- Error rate
- Documents retrieved per query

**Traces:**
- Document upload flow
- RAG query flow
- Embedding generation
- Vector search operations

## Data Flow

### Ingestion Flow

```
1. Client uploads document (PDF/DOCX/HTML)
2. API validates file (type, size)
3. Document saved temporarily
4. Loader extracts text + metadata
5. Text chunked into overlapping segments
6. Chunks batched for embedding
7. Embeddings generated (OpenAI/Cohere)
8. Vectors + metadata stored in Weaviate
9. Temporary file deleted
10. Response sent to client
```

### Query Flow

```
1. Client sends query text
2. Check semantic cache (Redis)
   - Hit: Return cached response
   - Miss: Continue
3. Embed query text
4. Search Weaviate for similar vectors
5. Filter by similarity threshold
6. [Optional] Rerank results
7. Format context from top-k documents
8. Generate answer using LLM
9. Format response with sources
10. Cache result in Redis
11. Send to client
```

## Scaling Considerations

### Horizontal Scaling

- **API**: Stateless, can scale to N instances
- **Weaviate**: Supports clustering for read replicas
- **Redis**: Can use cluster mode or read replicas

### Vertical Scaling

- **API**: CPU-bound during embedding
- **Weaviate**: Memory-bound (index in RAM)
- **Redis**: Memory-bound (cache storage)

### Bottlenecks

1. **Embedding API**: Rate limits from providers
   - Solution: Batch requests, use caching
2. **Vector Search**: Latency increases with collection size
   - Solution: Use namespaces, optimize HNSW parameters
3. **LLM Generation**: Slowest part of pipeline
   - Solution: Streaming responses, use faster models

## Security

### Authentication

- JWT tokens for API access
- API keys stored in environment variables
- Secrets management (AWS Secrets Manager, GCP Secret Manager)

### Data Isolation

- Project-level isolation via `project_id` field
- User-level isolation via `user_id` field
- Can implement row-level security in Weaviate

### Network Security

- All internal services communicate over private network
- API exposed via load balancer/reverse proxy
- HTTPS/TLS for all external communication

## Cost Optimization

### Strategies

1. **Embedding Caching**: Reduces API calls by ~40%
2. **Semantic Caching**: Reduces LLM calls for similar queries
3. **Batch Processing**: Lower latency, better throughput
4. **Right-sizing**: Use smaller models where appropriate

### Cost Breakdown (per 1000 queries)

- Embeddings (OpenAI): ~$0.02
- LLM Generation (GPT-4o): ~$0.50-1.00
- Infrastructure (Cloud Run): ~$0.05
- **Total**: ~$0.60/1000 queries

With 40% cache hit rate: ~$0.40/1000 queries

## Deployment Architecture

### Development
```
Docker Compose
├── API (1 instance)
├── Weaviate (1 instance)
└── Redis (1 instance)
```

### Production (Cloud Run example)
```
Load Balancer
├── API Service (2-10 instances, auto-scaled)
├── Weaviate (Cloud or self-hosted)
└── Redis (Memorystore/ElastiCache)
```

## Future Enhancements

1. **Hybrid Search**: Combine semantic + keyword search
2. **Multi-modal RAG**: Support images, tables
3. **Fine-tuned Models**: Domain-specific embeddings
4. **Advanced Reranking**: Cross-encoder or LLM-based
5. **Conversation Memory**: Multi-turn dialogues
6. **Data Pipelines**: Automated ingestion from sources


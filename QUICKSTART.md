# RAGaaS Quick Start Guide

Get your RAG system up and running in under 10 minutes.

## Prerequisites

- Docker & Docker Compose installed
- Python 3.11+ (for local development)
- OpenAI API key (required)
- Anthropic API key (optional)

## 1. Clone & Setup

```bash
# Clone repository
git clone https://github.com/salcamo/RAGaaS.git
cd RAGaaS

# Create environment file
cp .env.example .env

# Edit .env with your API keys (required!)
nano .env
# Add your OPENAI_API_KEY=sk-...
```

## 2. Start with Docker Compose

```bash
# Start all services
docker-compose up -d

# Check logs
docker-compose logs -f api

# Wait for services to be ready (~30 seconds)
```

## 3. Verify Installation

```bash
# Check health
curl http://localhost:8000/health

# Response: {"status":"healthy","service":"ragaas"}
```

## 4. Upload Your First Document

```bash
# Upload a PDF
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -F "file=@your-document.pdf" \
  -F "embedding_provider=openai" \
  -F "project_id=test-project"

# Response:
# {
#   "document_id": "abc-123",
#   "filename": "your-document.pdf",
#   "chunk_count": 42,
#   "status": "success"
# }
```

## 5. Query Your Documents

```bash
# Ask a question
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is the main topic of the document?",
    "top_k": 3,
    "similarity_threshold": 0.7,
    "project_id": "test-project"
  }'

# You'll get:
# - An AI-generated answer
# - Source documents with similarity scores
# - Latency metrics
```

## 6. View Metrics

```bash
# Check system metrics
curl http://localhost:8000/api/v1/metrics

# Response includes:
# - Query performance (latency, cache hit rate)
# - Ingestion stats (documents, chunks)
# - Cost tracking
# - Error rates
```

## 7. Explore the API

Visit http://localhost:8000/docs for interactive API documentation (Swagger UI).

### Key Endpoints:

- **POST /api/v1/documents/upload** - Upload documents
- **POST /api/v1/query** - Query with RAG
- **GET /api/v1/search** - Semantic search only
- **GET /api/v1/metrics** - System metrics
- **GET /health** - Health check

## Common Issues

### Service won't start

```bash
# Check logs
docker-compose logs

# Common fix: Port already in use
# Edit docker-compose.yml to change ports
```

### "Connection refused" errors

```bash
# Ensure Weaviate is ready
curl http://localhost:8080/v1/.well-known/ready

# If not ready, wait 30 more seconds
```

### Upload fails with 422

- Check file type is supported (PDF, DOCX, HTML, TXT, MD)
- Verify file size is under 50MB (configurable in .env)

### Query fails with 500

- Ensure you've uploaded at least one document
- Check that OPENAI_API_KEY is set correctly
- View API logs: `docker-compose logs api`

## Next Steps

### 1. Try Different Configurations

```python
# Use Anthropic instead of OpenAI
curl -X POST http://localhost:8000/api/v1/query \
  -d '{"query": "...", "llm_provider": "anthropic"}'
```

### 2. Explore Caching

```bash
# First query (cold - slow)
time curl -X POST ... # ~2 seconds

# Second identical query (cached - fast)
time curl -X POST ... # ~100ms
```

### 3. Use the Python Client

```python
# See examples/basic_usage.py
python examples/basic_usage.py
```

### 4. Monitor Performance

#### Built-in Metrics API

```bash
# View all metrics
curl http://localhost:8000/api/v1/metrics

# Query-specific metrics
curl http://localhost:8000/api/v1/metrics/queries
# Returns:
# - Average latency, p50, p95, p99
# - Cache hit rate
# - Error rate
# - Total cost and token usage

# Ingestion metrics
curl http://localhost:8000/api/v1/metrics/ingestion
# Returns:
# - Total documents processed
# - Total chunks created
# - Average processing time
# - Success rate
```

#### Enable LangSmith Tracing (Optional)

For detailed LLM observability:

1. Sign up at https://smith.langchain.com
2. Get your API key
3. Add to .env:
```bash
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=your-key
LANGCHAIN_PROJECT=ragaas-dev
```
4. Restart: `docker-compose restart api`
5. View traces at https://smith.langchain.com

```bash
# Check LangSmith integration
curl http://localhost:8000/api/v1/health/metrics

# View recent runs via API
curl http://localhost:8000/api/v1/metrics/langsmith/runs?limit=10
```

## Development Mode

```bash
# Install dependencies with Poetry
poetry install

# Run locally (without Docker)
poetry run uvicorn src.main:app --reload

# Run tests
poetry run pytest

# Format code
poetry run black src tests
poetry run ruff check --fix src tests
```

## Stopping Services

```bash
# Stop services (keep data)
docker-compose down

# Stop and remove all data
docker-compose down -v
```

## Production Deployment

For production deployment guides, see:
- [AWS Deployment](docs/deployment/aws.md)
- [GCP Deployment](docs/deployment/gcp.md)
- [Azure Deployment](docs/deployment/azure.md)

## Getting Help

- Documentation: [docs/](docs/)
- Issues: GitHub Issues
- Examples: [examples/](examples/)

## Useful Commands

```bash
# View all services
docker-compose ps

# View logs for specific service
docker-compose logs -f api

# Restart a service
docker-compose restart api

# Run tests in Docker
docker-compose exec api pytest

# Check metrics
curl http://localhost:8000/api/v1/metrics | jq

# Access Redis CLI
docker-compose exec redis redis-cli

# Check cache stats
docker-compose exec redis redis-cli info stats

# Check Weaviate schema
curl http://localhost:8080/v1/schema

# View Prometheus metrics
curl http://localhost:8000/metrics
```

## Monitoring in Production

### Prometheus + Grafana (Recommended)

```bash
# Start with full monitoring stack
docker-compose -f docker-compose.monitoring.yml up -d

# Access Grafana
open http://localhost:3000
# Default credentials: admin/admin

# Prometheus UI
open http://localhost:9090
```

Pre-configured Grafana dashboards include:
- Request latency (p50, p95, p99)
- Request rate and error rate
- Cache hit ratio
- Resource usage (CPU, memory)
- Cost tracking

### Custom Metrics Integration

The metrics API returns JSON, perfect for integration with:
- **DataDog**: Use the HTTP API integration
- **New Relic**: Custom events API
- **CloudWatch**: Custom metrics
- **Your own dashboard**: Poll `/api/v1/metrics` endpoint

Example integration:

```python
import requests
import time

while True:
    metrics = requests.get("http://localhost:8000/api/v1/metrics").json()
    
    # Send to your monitoring service
    print(f"Avg Latency: {metrics['query']['avg_latency_ms']}ms")
    print(f"Cache Hit Rate: {metrics['query']['cache_hit_rate']}")
    
    time.sleep(60)  # Poll every minute
```

---

**You're ready to build with RAGaaS! 🚀**

For more advanced usage, check out the full documentation in the `docs/` directory.


# RAGaaS - Retrieval-Augmented Generation as a Service

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

Production-ready RAG (Retrieval-Augmented Generation) system with comprehensive monitoring, semantic caching, and multi-cloud deployment support.

## 🚀 Features

- **Multi-Format Document Processing**: PDF, DOCX, HTML, TXT, Markdown
- **Flexible Embedding Models**: OpenAI, Cohere, open-source sentence-transformers
- **Vector Database**: Weaviate with multi-tenancy support
- **Semantic Caching**: Redis-based caching with similarity matching
- **Comprehensive Monitoring**: 
  - Built-in metrics API with latency tracking (p50, p95, p99)
  - LangSmith integration for LLM observability and tracing
  - Query and ingestion performance metrics
  - Cache hit rate monitoring
  - Cost and token usage tracking
- **Prometheus Metrics**: Native Prometheus instrumentation for production monitoring
- **Authentication & Rate Limiting**: JWT-based auth with configurable rate limits
- **Multi-Cloud Ready**: Docker-based deployment with guides for AWS, GCP, Azure
- **API-First Design**: RESTful API with OpenAPI documentation

## 📋 Prerequisites

- Python 3.11+
- Docker and Docker Compose
- Poetry (for dependency management)
- API keys for LLM providers (OpenAI, Anthropic, Cohere)

## 🔧 Quick Start

### 1. Clone and Setup

```bash
git clone https://github.com/salcamo/RAGaaS.git
cd RAGaaS

# Create .env file from template
make setup
# Edit .env with your API keys
```

### 2. Install Dependencies

```bash
# Using Poetry
make install

# Or manually
poetry install
```

### 3. Start Services with Docker Compose

```bash
# Start all services (API + Weaviate + Redis)
make up

# Or with monitoring stack (includes Prometheus + Grafana)
make up-monitoring
```

### 4. Verify Installation

```bash
# Check service health
make health

# Or manually
curl http://localhost:8000/health
```

## 📚 API Documentation

Once the services are running, access the interactive API documentation at:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## 🏗️ Architecture

```
┌─────────────┐      ┌──────────────┐      ┌──────────────┐
│   Client    │─────▶│  FastAPI     │─────▶│   Weaviate   │
│             │      │     API      │      │  Vector DB   │
└─────────────┘      └──────────────┘      └──────────────┘
                            │
                            ├─────▶ Redis (Caching)
                            │
                            ├─────▶ LangSmith (Monitoring)
                            │
                            └─────▶ LLM Providers
                                    (OpenAI, Anthropic)
```

## 🔑 Configuration

Key environment variables (see `.env.example` for full list):

```bash
# LLM API Keys
OPENAI_API_KEY=your-key
ANTHROPIC_API_KEY=your-key

# LangSmith Monitoring
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=your-key

# RAG Parameters
CHUNK_SIZE=1000
TOP_K_RESULTS=5
SIMILARITY_THRESHOLD=0.6
```

## 📊 Monitoring

RAGaaS includes comprehensive monitoring out of the box:

### Built-in Metrics API

```bash
# Get all metrics
curl http://localhost:8000/api/v1/metrics

# Query-specific metrics (latency, cache hit rate, costs)
curl http://localhost:8000/api/v1/metrics/queries

# Ingestion metrics (documents processed, chunks created)
curl http://localhost:8000/api/v1/metrics/ingestion

# Health check for metrics collection
curl http://localhost:8000/api/v1/health/metrics
```

### Metrics Included

**Query Metrics:**
- Average, p50, p95, p99 latency
- Cache hit rate
- Error rate
- Total cost (USD)
- Token usage

**Ingestion Metrics:**
- Documents processed
- Total chunks created
- Average processing time
- Success rate
- Embedding latency

### LangSmith Integration (Optional)

Enable LLM tracing and observability:

```bash
# Add to .env
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=your-key
LANGCHAIN_PROJECT=ragaas

# View LangSmith runs via API
curl http://localhost:8000/api/v1/metrics/langsmith/runs
```

Visit [LangSmith](https://smith.langchain.com) to view detailed traces, prompts, and responses.

### Prometheus Metrics

For production monitoring, Prometheus metrics are automatically exposed:

```bash
# Access metrics endpoint
curl http://localhost:8000/metrics

# Start with monitoring stack
docker-compose -f docker-compose.monitoring.yml up -d
```

Grafana dashboards available at `http://localhost:3000` (admin/admin)

## 💻 Development

```bash
# Run tests
make test

# Run tests with coverage (target: 30%+)
make test-coverage

# Lint code
make lint

# Format code
make format

# View logs
make logs
```

## 📦 Project Structure

```
RAGaaS/
├── src/
│   ├── api/              # API routes and middleware
│   │   └── routes/       # API endpoints (ingest, query, monitoring)
│   ├── ingestion/        # Document processing
│   ├── embeddings/       # Embedding providers
│   ├── retrieval/        # RAG logic
│   ├── vector_store/     # Weaviate client
│   ├── caching/          # Redis caching (semantic + embeddings)
│   └── monitoring/       # Metrics collection & LangSmith integration
├── tests/                # Test suite (42%+ coverage)
├── docs/                 # Documentation
│   └── deployment/       # Cloud deployment guides
├── examples/             # Usage examples
├── .github/workflows/    # CI/CD pipelines
└── docker-compose.yml    # Service orchestration
```

## 🚢 Deployment

See detailed deployment guides in `docs/deployment/`:

- [AWS Deployment](docs/deployment/aws.md)
- [GCP Deployment](docs/deployment/gcp.md)
- [Azure Deployment](docs/deployment/azure.md)

## 🤝 Contributing

Contributions are welcome! Please read our contributing guidelines before submitting PRs.

## 📝 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🔗 Links

- **Portfolio**: https://salcamo.github.io/
- **LinkedIn**: https://linkedin.com/in/salvador-campos-molins/
- **GitHub**: https://github.com/salcamo

## 📮 Contact

Salvador Campos Molins - salvacamposmolins99@gmail.com

## 🎯 Next Steps

1. **Set up your environment**: Copy `.env.example` to `.env` and add your API keys
2. **Install dependencies**: `make install` or `poetry install`
3. **Start services**: `make up` or `docker-compose up -d`
4. **Test the API**: Follow the [Quick Start Guide](QUICKSTART.md)

See [QUICKSTART.md](QUICKSTART.md) for a complete walkthrough!

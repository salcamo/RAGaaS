# Contributing to RAGaaS

Thank you for considering contributing to RAGaaS! This document provides guidelines for contributions.

## Development Setup

```bash
# Clone the repository
git clone https://github.com/salcamo/RAGaaS.git
cd RAGaaS

# Install Poetry (if not already installed)
curl -sSL https://install.python-poetry.org | python3 -

# Install dependencies
poetry install --with dev,docs

# Set up pre-commit hooks (optional but recommended)
poetry run pre-commit install
```

## Development Workflow

1. **Create a branch**
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Make your changes**
   - Write code following the style guide
   - Add tests for new functionality
   - Update documentation

3. **Run tests and linters**
   ```bash
   # Run tests
   make test

   # Run linters
   make lint

   # Format code
   make format
   ```

4. **Commit your changes**
   ```bash
   git add .
   git commit -m "feat: add new feature"
   ```

   Follow [Conventional Commits](https://www.conventionalcommits.org/):
   - `feat:` New feature
   - `fix:` Bug fix
   - `docs:` Documentation changes
   - `style:` Code style changes
   - `refactor:` Code refactoring
   - `test:` Test additions/changes
   - `chore:` Build/tooling changes

5. **Push and create a Pull Request**
   ```bash
   git push origin feature/your-feature-name
   ```

## Code Style

- **Python**: Follow PEP 8
- **Line length**: 100 characters
- **Formatting**: Use Black (run `make format`)
- **Linting**: Pass Ruff checks (run `make lint`)
- **Type hints**: Use type hints for function signatures

## Testing Guidelines

### Unit Tests

```python
# tests/test_module.py
import pytest

def test_function():
    """Test description."""
    result = your_function()
    assert result == expected
```

### Integration Tests

```python
@pytest.mark.asyncio
async def test_integration():
    """Test integration between components."""
    # Test code
```

### Test Coverage

- Aim for >80% coverage
- Test edge cases and error conditions
- Use mocks for external services

## Adding New Features

### 1. Document Loaders

To add a new document format:

```python
# src/ingestion/new_loader.py
from src.ingestion.base import DocumentLoader, Document

class NewFormatLoader(DocumentLoader):
    def validate(self) -> bool:
        # Validation logic
        pass

    async def load(self) -> list[Document]:
        # Loading logic
        pass
```

### 2. Embedding Providers

To add a new embedding provider:

```python
# src/embeddings/providers.py
class NewEmbeddingProvider(BaseEmbeddingProvider):
    def __init__(self):
        super().__init__()
        self.provider_name = "new-provider"
        # ... initialization

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        # Implementation
        pass
```

### 3. API Endpoints

To add a new endpoint:

```python
# src/api/routes/new_route.py
from fastapi import APIRouter

router = APIRouter()

@router.get("/new-endpoint")
async def new_endpoint():
    # Implementation
    pass
```

Then register in `src/main.py`:

```python
from src.api.routes import new_route

app.include_router(new_route.router, prefix="/api/v1", tags=["new"])
```

## Documentation

- Update README.md for significant changes
- Add docstrings to all functions and classes
- Update relevant documentation in `docs/`
- Add examples to `examples/` for new features

## Pull Request Process

1. **Update CHANGELOG.md** (if applicable)
2. **Update documentation**
3. **Ensure all tests pass**
4. **Request review from maintainer**
5. **Address review comments**
6. **Squash commits if requested**

## Pull Request Template

```markdown
## Description
Brief description of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update

## Testing
- [ ] Unit tests added/updated
- [ ] Integration tests added/updated
- [ ] Manual testing completed

## Checklist
- [ ] Code follows style guidelines
- [ ] Tests pass locally
- [ ] Documentation updated
- [ ] CHANGELOG updated (if applicable)
```

## Questions?

Feel free to open an issue for:
- Bug reports
- Feature requests
- Questions about contributing
- General discussion

## License

By contributing, you agree that your contributions will be licensed under the MIT License.


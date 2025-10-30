.PHONY: help install dev build up down logs test lint format clean

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Available targets:'
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  %-15s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Install dependencies with Poetry
	poetry install

dev: ## Install dependencies including dev tools
	poetry install --with dev,docs

build: ## Build Docker images
	docker-compose build

up: ## Start all services
	docker-compose up -d

up-monitoring: ## Start all services including monitoring stack
	docker-compose --profile monitoring up -d

down: ## Stop all services
	docker-compose down

down-volumes: ## Stop all services and remove volumes
	docker-compose down -v

logs: ## Show logs from all services
	docker-compose logs -f

logs-api: ## Show logs from API service only
	docker-compose logs -f api

restart: ## Restart all services
	docker-compose restart

test: ## Run tests with coverage
	poetry run pytest

test-verbose: ## Run tests with verbose output
	poetry run pytest -v -s

test-coverage: ## Run tests and generate HTML coverage report
	poetry run pytest --cov=src --cov-report=html
	@echo "Coverage report generated in htmlcov/index.html"

lint: ## Run linting checks
	poetry run ruff check src tests
	poetry run mypy src

format: ## Format code with black and ruff
	poetry run black src tests
	poetry run ruff check --fix src tests

format-check: ## Check if code is formatted correctly
	poetry run black --check src tests
	poetry run ruff check src tests

clean: ## Clean up generated files
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name "*.coverage" -delete
	rm -rf .pytest_cache htmlcov .mypy_cache .ruff_cache
	rm -rf dist build *.egg-info

init-db: ## Initialize Weaviate database schema
	poetry run python scripts/init_weaviate.py

shell-api: ## Open shell in API container
	docker-compose exec api /bin/bash

shell-redis: ## Open Redis CLI
	docker-compose exec redis redis-cli

shell-weaviate: ## Check Weaviate status
	curl http://localhost:8080/v1/meta

health: ## Check health of all services
	@echo "Checking API..."
	@curl -f http://localhost:8000/health || echo "API is down"
	@echo "\nChecking Weaviate..."
	@curl -f http://localhost:8080/v1/.well-known/ready || echo "Weaviate is down"
	@echo "\nChecking Redis..."
	@docker-compose exec -T redis redis-cli ping || echo "Redis is down"

setup: ## Initial setup - create .env from example
	@if [ ! -f .env ]; then \
		cp .env.example .env; \
		echo ".env file created. Please edit it with your API keys."; \
	else \
		echo ".env file already exists."; \
	fi

docker-push: ## Push Docker image to registry
	docker-compose build
	docker tag ragaas-api:latest ghcr.io/salcamo/ragaas:latest
	docker push ghcr.io/salcamo/ragaas:latest

pre-commit: ## Run pre-commit checks
	poetry run pre-commit run --all-files


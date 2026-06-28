.PHONY: help install test test-fast lint format type-check clean run docker-build docker-run all

help: ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install dependencies in editable mode
	pip install -e ".[dev]"

test: ## Run all tests with coverage
	pytest --cov=src --cov-report=term-missing

test-fast: ## Run tests excluding slow/LLM tests
	pytest -m "not slow" --cov=src --cov-report=term-missing

lint: ## Run ruff linter
	ruff check src tests

format: ## Format code with ruff
	ruff format src tests

format-check: ## Check formatting without modifying
	ruff format --check src tests

type-check: ## Run mypy type checker
	mypy src

clean: ## Remove build artifacts
	rm -rf build/ dist/ *.egg-info .pytest_cache .coverage htmlcov/
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete

run: ## Run the main application (override per project)
	python src/main.py

# Project-specific commands — uncomment and customize:
#
# eval: ## Run evaluation suite
# 	python src/eval_runner.py
#
# dashboard: ## Launch Streamlit dashboard
# 	streamlit run src/dashboard.py
#
# ingest: ## Ingest sample documents
# 	python src/ingest.py sample_docs/
#
# docker-build: ## Build Docker image
# 	docker build -t ai-project-name:latest .
#
# docker-run: ## Run with Docker Compose
# 	docker-compose up

all: format lint type-check test ## Run all checks (format, lint, type, test)

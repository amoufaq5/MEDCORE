.PHONY: bootstrap dev test lint train-setup clean

bootstrap: ## Install all dependencies and set up local environment
	@echo "==> Setting up Python virtual environment..."
	python3 -m venv .venv
	. .venv/bin/activate && pip install --upgrade pip
	. .venv/bin/activate && pip install -r backend/requirements.txt || true
	@echo "==> Installing frontend dependencies..."
	cd frontend && npm install || true
	@echo "==> Installing mobile dependencies..."
	cd mobile && npm install || true
	@echo "==> Copying .env.example to .env if not present..."
	test -f .env || cp .env.example .env
	@echo "==> Starting dev services..."
	docker compose -f docker-compose.dev.yml up -d
	@echo "==> Bootstrap complete."

dev: ## Start all development services
	docker compose -f docker-compose.dev.yml up -d
	@echo "==> Dev services started."
	@echo "    Postgres : localhost:5432"
	@echo "    MongoDB  : localhost:27017"
	@echo "    Redis    : localhost:6379"

test: ## Run all tests
	@echo "==> Running backend tests..."
	. .venv/bin/activate && pytest backend/ -v --tb=short || true
	@echo "==> Running frontend tests..."
	cd frontend && npm test -- --watchAll=false || true

lint: ## Run linters across the project
	@echo "==> Linting backend..."
	. .venv/bin/activate && ruff check backend/ --fix || true
	. .venv/bin/activate && mypy backend/ --ignore-missing-imports || true
	@echo "==> Linting frontend..."
	cd frontend && npx eslint . || true

train-setup: ## Prepare training environment (download base model, check GPU)
	@echo "==> Checking CUDA availability..."
	python3 -c "import torch; print('CUDA available:', torch.cuda.is_available()); print('Devices:', torch.cuda.device_count())" || echo "PyTorch not installed"
	@echo "==> Creating checkpoint directories..."
	mkdir -p checkpoints/medcore-v1 checkpoints/router
	@echo "==> Train setup complete."

clean: ## Remove build artifacts, caches, and containers
	@echo "==> Stopping dev containers..."
	docker compose -f docker-compose.dev.yml down -v || true
	@echo "==> Removing Python caches..."
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .mypy_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .ruff_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	rm -rf build/ dist/ *.egg
	@echo "==> Removing node artifacts..."
	rm -rf frontend/node_modules frontend/.next mobile/node_modules mobile/.expo
	@echo "==> Removing virtual environment..."
	rm -rf .venv
	@echo "==> Clean complete."

.PHONY: help install dev run clean format lint test check

# Default target
help:
	@echo "🚀 GPT Usage Limiter - Available Commands"
	@echo "=========================================="
	@echo ""
	@echo "Development:"
	@echo "  make install    - Install all dependencies"
	@echo "  make dev        - Run development server with auto-reload"
	@echo "  make run        - Run production server"
	@echo ""
	@echo "Code Quality:"
	@echo "  make format     - Format code with black and isort"
	@echo "  make lint       - Run linting checks"
	@echo "  make test       - Run test suite (when available)"
	@echo "  make check      - Run all checks (format + lint + test)"
	@echo ""
	@echo "Maintenance:"
	@echo "  make clean      - Clean up cache and generated files"
	@echo "  make clean-db   - Remove SQLite database"
	@echo "  make logs       - Show recent logs"
	@echo ""
	@echo "Docker (Future):"
	@echo "  make docker-build  - Build Docker image"
	@echo "  make docker-run    - Run Docker container"
	@echo ""

# Installation
install:
	@echo "📦 Installing dependencies..."
	pip install -r requirements.txt
	@echo "✅ Installation complete!"

install-dev:
	@echo "📦 Installing development dependencies..."
	pip install -r requirements.txt
	pip install black isort pylint mypy pytest pytest-asyncio pytest-cov
	@echo "✅ Development dependencies installed!"

# Running
dev:
	@echo "🚀 Starting development server..."
	@echo "📊 Dashboard: http://localhost:8000/"
	@echo "🔌 Proxy URL: http://localhost:8000/v1"
	uvicorn main:app --reload --host 0.0.0.0 --port 8000

run:
	@echo "🚀 Starting production server..."
	python main.py

# Code quality
format:
	@echo "🎨 Formatting code..."
	black app/ main.py example_client.py
	isort app/ main.py example_client.py
	@echo "✅ Code formatted!"

lint:
	@echo "🔍 Running linting checks..."
	pylint app/ main.py
	mypy app/ main.py
	@echo "✅ Linting complete!"

test:
	@echo "🧪 Running tests..."
	pytest tests/ -v --cov=app --cov-report=html
	@echo "✅ Tests complete! Coverage report: htmlcov/index.html"

check: format lint test
	@echo "✅ All checks passed!"

# Maintenance
clean:
	@echo "🧹 Cleaning up..."
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name "*.pyd" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".coverage" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "htmlcov" -exec rm -rf {} + 2>/dev/null || true
	@echo "✅ Cleanup complete!"

clean-db:
	@echo "🗑️  Removing database..."
	rm -f usage_data.db
	@echo "✅ Database removed!"

logs:
	@echo "📋 Recent logs..."
	@if [ -f app.log ]; then tail -50 app.log; else echo "No logs found"; fi

# Docker commands (for future implementation)
docker-build:
	@echo "🐳 Building Docker image..."
	docker build -t gpt-usage-limiter:latest .
	@echo "✅ Docker image built!"

docker-run:
	@echo "🐳 Running Docker container..."
	docker run -d \
		-p 8000:8000 \
		-v $(PWD)/.env:/app/.env \
		-v $(PWD)/usage_data.db:/app/usage_data.db \
		--name gpt-usage-limiter \
		gpt-usage-limiter:latest
	@echo "✅ Container running at http://localhost:8000"

docker-stop:
	@echo "🛑 Stopping Docker container..."
	docker stop gpt-usage-limiter
	docker rm gpt-usage-limiter
	@echo "✅ Container stopped!"

# Database management
db-backup:
	@echo "💾 Backing up database..."
	cp usage_data.db usage_data.db.backup.$(shell date +%Y%m%d_%H%M%S)
	@echo "✅ Database backed up!"

db-restore:
	@echo "⚠️  This will restore from the latest backup"
	@echo "Press Ctrl+C to cancel, or Enter to continue..."
	@read dummy
	cp $(shell ls -t usage_data.db.backup.* | head -1) usage_data.db
	@echo "✅ Database restored!"

# Environment setup
setup:
	@echo "🔧 Setting up environment..."
	@if [ ! -f .env ]; then \
		cp .env.example .env; \
		echo "✅ Created .env file from .env.example"; \
		echo "⚠️  Please edit .env with your configuration"; \
	else \
		echo "⚠️  .env already exists, skipping..."; \
	fi

# Quick start
quickstart: setup install
	@echo ""
	@echo "🎉 Setup complete!"
	@echo ""
	@echo "Next steps:"
	@echo "1. Edit .env file with your configuration"
	@echo "2. Run 'make dev' to start the server"
	@echo "3. Open http://localhost:8000 in your browser"
	@echo ""

# Stats and info
stats:
	@echo "📊 Project Statistics"
	@echo "===================="
	@echo ""
	@echo "Lines of code:"
	@find app/ -name "*.py" -exec wc -l {} + | tail -1
	@echo ""
	@echo "Number of files:"
	@find app/ -name "*.py" | wc -l
	@echo ""
	@echo "Database size:"
	@if [ -f usage_data.db ]; then du -h usage_data.db; else echo "No database yet"; fi
	@echo ""

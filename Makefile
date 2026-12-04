.PHONY: dev backend frontend build lint test import-data

backend:
	.venv/bin/p2p3 serve --host 127.0.0.1 --port 8000

frontend:
	cd frontend && npm run dev

dev:
	@echo "Starting FastAPI backend (127.0.0.1:8000) and FORESTGUARD Next.js frontend (127.0.0.1:3000)..."
	@trap 'kill 0' INT TERM EXIT; \
	.venv/bin/p2p3 serve --host 127.0.0.1 --port 8000 & \
	(cd frontend && npm run dev -- -H 127.0.0.1 -p 3000) & \
	wait

import-data:
	.venv/bin/p2p3 init-db
	.venv/bin/p2p3 import-data

test:
	.venv/bin/pytest -q

lint:
	cd frontend && npm run lint

build:
	cd frontend && npm run build

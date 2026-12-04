.PHONY: dev backend drone demo frontend build lint test test-drone import-data stop

backend:
	.venv/bin/p2p3 serve --host 127.0.0.1 --port 8000

drone:
	cd backend && PYTHONPATH=. ../.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8001

demo:
	.venv/bin/python demo/serve_demo.py --host 127.0.0.1 --port 8765

frontend:
	cd frontend && npm run dev -- -H 127.0.0.1 -p 3000

dev:
	@echo "Starting P2/P3 Wildfire API (8000), Drone Ops API (8001), and FORESTGUARD UI (3000)..."
	@trap 'kill 0' INT TERM EXIT; \
	.venv/bin/p2p3 serve --host 127.0.0.1 --port 8000 & \
	(cd backend && PYTHONPATH=. ../.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8001) & \
	(cd frontend && npm run dev -- -H 127.0.0.1 -p 3000) & \
	wait

stop:
	-@fuser -k 3000/tcp 8000/tcp 8001/tcp 2>/dev/null || true

import-data:
	.venv/bin/p2p3 init-db
	.venv/bin/p2p3 import-data

test:
	.venv/bin/pytest -q

test-drone:
	cd backend && PYTHONPATH=. ../.venv/bin/pytest -q -p no:cacheprovider -W ignore::DeprecationWarning --ignore=tests/test_e2e_integration.py

lint:
	cd frontend && npm run lint

build:
	cd frontend && npm run build

.PHONY: up down logs test lint frontend-build backend-dev frontend-dev

up:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f

test:
	cd backend && pytest

lint:
	cd backend && ruff check app tests

frontend-build:
	cd frontend && npm ci && npm run build

backend-dev:
	cd backend && uvicorn app.main:app --reload

frontend-dev:
	cd frontend && npm run dev

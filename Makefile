.PHONY: up down build logs migrate migration seed test format lint

up:
	docker compose up --build

down:
	docker compose down

build:
	docker compose build

logs:
	docker compose logs -f api

migrate:
	docker compose run --rm api alembic upgrade head

migration:
	docker compose run --rm api alembic revision --autogenerate -m "$(m)"

seed:
	docker compose run --rm api python -m app.db.seed

test:
	docker compose run --rm api pytest

format:
	docker compose run --rm api ruff format .

lint:
	docker compose run --rm api ruff check .

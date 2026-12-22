COMPOSE := docker compose

.PHONY: up up-ml up-obs down logs migrate downgrade seed test lint typecheck format build eval demo web-dev web-test e2e loadtest deploy-check

up:
	$(COMPOSE) up -d --build --wait

up-ml:
	$(COMPOSE) --profile ml up -d --build --wait

down:
	$(COMPOSE) down -v

logs:
	$(COMPOSE) logs -f backend worker web

migrate:
	$(COMPOSE) exec -T backend alembic upgrade head

downgrade:
	$(COMPOSE) exec -T backend alembic downgrade base

seed:
	$(COMPOSE) exec -T backend python -m app.scripts.seed

test:
	$(COMPOSE) exec -T backend pytest --cov=app --cov-report=term-missing

eval:
	$(COMPOSE) exec -T -e PYTHONPATH=/app:/ backend python -m evals.runner --mode ci

demo:
	$(COMPOSE) exec -T backend python -m app.scripts.demo

web-dev:
	cd web && npm run dev

web-test:
	cd web && npm run lint && npm run typecheck && npm test

e2e:
	cd web && npx playwright test

up-obs:
	$(COMPOSE) --profile obs up -d --build --wait

loadtest:
	k6 run loadtest/live_k6.js

deploy-check:
	PROD_ENV_FILE=.env.prod.example $(COMPOSE) -f docker-compose.prod.yml --env-file .env.prod.example config -q

lint:
	$(COMPOSE) exec -T backend ruff check app tests alembic /evals
	$(COMPOSE) exec -T backend ruff format --check app tests alembic /evals
	$(COMPOSE) exec -T backend mypy app

typecheck:
	$(COMPOSE) exec -T backend mypy app

format:
	$(COMPOSE) exec -T backend ruff check --fix app tests alembic /evals
	$(COMPOSE) exec -T backend ruff format app tests alembic /evals

build:
	$(COMPOSE) build

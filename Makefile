# Convenience targets (Linux/macOS/WSL). Windows users: see scripts/*.ps1.
COMPOSE ?= docker compose

.PHONY: help env check up up-dev down logs ps health smoke test test-backend test-frontend lint e2e backup k8s-render dashboards

help:            ## List targets
	@grep -E '^[a-z0-9-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'

env:             ## Create .env with generated secrets (never overwrites)
	python3 scripts/init_env.py

check:           ## Verify prerequisites
	python3 scripts/check_prereqs.py

up: env          ## Build and start the stack
	$(COMPOSE) up -d --build
	python3 scripts/healthcheck.py --wait 180

up-dev: env      ## Start with development overrides (API and Postgres on localhost)
	$(COMPOSE) -f docker-compose.yml -f docker-compose.dev.yml up -d --build

down:            ## Stop the stack (keeps data)
	$(COMPOSE) --profile ci down

logs:            ## Follow API and worker logs
	$(COMPOSE) logs -f api worker

ps:
	$(COMPOSE) ps

health:          ## Check every component
	python3 scripts/healthcheck.py

smoke:           ## Inject a fault, verify detection and recovery
	DEMO_USER_PASSWORD=$$(grep '^DEMO_USER_PASSWORD=' .env | cut -d= -f2-) python3 scripts/smoke_test.py

test: test-backend test-frontend  ## Unit and integration tests

test-backend:
	cd backend && python -m pytest -q --cov

test-frontend:
	cd frontend && npm run test

lint:
	cd backend && ruff check .
	cd frontend && npm run lint && npm run typecheck

e2e:             ## Playwright journeys against the running stack
	cd frontend && E2E_PASSWORD=$$(grep '^DEMO_USER_PASSWORD=' ../.env | cut -d= -f2-) npx playwright test

backup:          ## pg_dump to backups/
	sh scripts/backup.sh

k8s-render:      ## Render the local Kubernetes overlay
	kubectl kustomize k8s/overlays/local

dashboards:      ## Regenerate Grafana dashboards from code
	python3 monitoring/grafana/build_dashboards.py

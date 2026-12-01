up:
	docker compose up -d --build
	@echo "waiting for n8n..."; for i in $$(seq 1 60); do curl -fs http://localhost:5678/healthz/readiness >/dev/null && break; sleep 2; done
	docker compose exec n8n n8n import:workflow --separate --input=/workflows
	@echo "n8n: http://localhost:5678   latest digest: http://localhost:8000"

down:
	docker compose down

test:
	python -m pytest -q

demo:
	python -m job_radar.cli demo

live:
	python -m job_radar.cli live --db var/seen.sqlite --out var/digest.html

core:
	uvicorn job_radar.api:create_app --factory --port 8000

.PHONY: up down test demo live core

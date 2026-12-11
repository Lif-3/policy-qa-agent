.PHONY: install run demo test eval eval-baseline mcp docker

install:
	python -m pip install -r requirements-dev.txt

run:
	uvicorn qa.main:app --reload

demo:
	DEMO_MODE=1 uvicorn qa.main:app --reload

test:
	DEMO_MODE=1 pytest -q

eval:
	python -m evals.run

eval-baseline:
	python -m evals.run --baseline

mcp:
	python -m qa.mcp_server

docker:
	docker compose up --build

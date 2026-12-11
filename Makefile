.PHONY: build lint test

build:
	npm --prefix frontend run typecheck && npm --prefix frontend run build && backend/.venv/bin/python -m compileall -q backend/app

lint:
	npm --prefix frontend run lint && backend/.venv/bin/ruff check backend

test:
	backend/.venv/bin/pytest backend/tests

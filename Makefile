.PHONY: venv install run test lint clean docker-build docker-up docker-down

VENV := .venv
PYTHON := $(VENV)/bin/python
PIP := $(VENV)/bin/pip

venv:
	python -m venv $(VENV)

install: venv
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt

run:
	$(VENV)/bin/streamlit run app.py

test:
	$(VENV)/bin/pytest -v --cov=src --cov-report=term-missing

lint:
	$(VENV)/bin/python -m pyflakes src app.py config.py || true

clean:
	rm -rf $(VENV) __pycache__ .pytest_cache .coverage htmlcov
	find . -name "__pycache__" -type d -exec rm -rf {} +

docker-build:
	docker compose build

docker-up:
	docker compose up -d

docker-down:
	docker compose down

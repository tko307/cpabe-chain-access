.PHONY: install test coverage run docker

install:
	python -m pip install -r requirements.txt

test:
	pytest -q

coverage:
	pytest --cov=app --cov-report=term-missing --cov-report=html

run:
	uvicorn app.main:app --host 0.0.0.0 --port $${APP_PORT:-1738} --reload

docker:
	docker compose up --build


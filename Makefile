.PHONY: up down verify-raw etl validate benchmark test clean

up:
	docker compose up -d postgis

down:
	docker compose down -v

verify-raw:
	PYTHONPATH=src python3 -m toronto_road_safety verify-raw

etl:
	docker compose --profile etl run --rm pipeline python -m toronto_road_safety run-db

validate:
	PYTHONPATH=src python3 -m toronto_road_safety validate

benchmark:
	docker compose --profile etl run --rm pipeline python -m toronto_road_safety benchmark

test:
	PYTHONPATH=src python3 -m unittest discover -s tests -v

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +

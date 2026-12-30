#!/usr/bin/env bash
set -euo pipefail

echo "Starting local PostGIS container..."
docker compose up -d postgis

echo "Verifying raw dataset SHA-256 checksums..."
PYTHONPATH=src python3 -m toronto_road_safety verify-raw

echo "Executing PostgreSQL/PostGIS ETL and QA validation..."
docker compose --profile etl run --rm pipeline python -m toronto_road_safety run-db

echo "Running EXPLAIN ANALYZE spatial benchmarks..."
docker compose --profile etl run --rm pipeline python -m toronto_road_safety benchmark

echo "Validating processed CSV, JSON, and GeoJSON exports..."
PYTHONPATH=src python3 -m toronto_road_safety validate

echo "Pipeline complete."

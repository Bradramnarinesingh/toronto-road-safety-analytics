"""Cross-platform PostgreSQL/PostGIS ETL & Benchmark Orchestrator.

Coordinates shapefile ingestion via GDAL ogr2ogr, CSV bulk loading via psycopg
COPY, sequential SQL stage execution, automated QA assertions, and live
EXPLAIN (ANALYZE, BUFFERS) benchmarks across Linux, macOS, Windows, Docker,
and GitHub Actions CI.
"""

from __future__ import annotations

import csv
import io
import json
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from .config import Settings


SHAPEFILE_LOAD_SPECS = [
    ("Neighbourhoods - 4326.zip", "Neighbourhoods - 4326.shp", "neighbourhoods", None),
    ("Centreline - Version 2 - 4326.zip", "Centreline - Version 2 - 4326.shp", "centreline", None),
    ("Traffic Signal - 4326.zip", "Traffic Signal - 4326.shp", "traffic_signals", None),
    (
        "Traffic_Collisions_Open_Data_-1227580869226816878.zip",
        "COLLISIONS_OPEN_DATA.shp",
        "traffic_collisions",
        "PEDESTRIAN = 'YES' AND OCC_DATE >= '2022/01/01' AND OCC_DATE < '2026/01/01'",
    ),
]


def _import_psycopg() -> Any:
    try:
        import psycopg  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "psycopg is required for live PostgreSQL/PostGIS execution. "
            "Install dependencies with `pip install -e .` or run inside Docker."
        ) from exc
    return psycopg


def _run_sql_file(conn: Any, sql_path: Path) -> None:
    sql_text = sql_path.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql_text)
    conn.commit()


def _load_shapefile_ogr2ogr(
    settings: Settings,
    zip_path: Path,
    shp_name: str,
    table_name: str,
    where_clause: str | None,
    work_dir: Path,
) -> None:
    if shutil.which("ogr2ogr") is None:
        raise RuntimeError("GDAL `ogr2ogr` binary not found in PATH.")

    extract_dir = work_dir / table_name
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(extract_dir)

    shp_path = extract_dir / shp_name
    cmd = [
        "ogr2ogr",
        "--config",
        "PG_USE_COPY",
        "YES",
        "-f",
        "PostgreSQL",
        settings.ogr_pg_dsn,
        str(shp_path),
        "-nln",
        f"raw.{table_name}",
        "-nlt",
        "PROMOTE_TO_MULTI",
        "-lco",
        "GEOMETRY_NAME=geom",
        "-overwrite",
    ]
    if where_clause:
        cmd.extend(["-where", where_clause])

    subprocess.run(cmd, check=True)


def _copy_csv_to_table(
    conn: Any,
    csv_path: Path,
    copy_sql: str,
    encoding: str = "utf-8",
) -> None:
    with conn.cursor() as cur:
        with csv_path.open("r", encoding=encoding, errors="replace") as fh:
            with cur.copy(copy_sql) as copy:
                while True:
                    chunk = fh.read(1024 * 1024)
                    if not chunk:
                        break
                    copy.write(chunk)
    conn.commit()


def run_postgis_pipeline(settings: Settings) -> dict[str, Any]:
    """Execute the full PostgreSQL/PostGIS ETL, QA validation, and export pipeline."""
    psycopg = _import_psycopg()
    sql_dir = settings.sql_dir

    with psycopg.connect(settings.pg_conninfo) as conn:
        # Stage 01: Extensions, schemas, and core DDL
        _run_sql_file(conn, sql_dir / "01_schema" / "00_extensions_and_schemas.sql")
        _run_sql_file(conn, sql_dir / "01_schema" / "01_core_tables.sql")
        _run_sql_file(conn, sql_dir / "02_staging" / "01_staging_tables.sql")

        # Stage 02: Ingest shapefiles (ogr2ogr) and CSVs (COPY)
        with tempfile.TemporaryDirectory(prefix="toronto_road_safety_") as tmp:
            work_dir = Path(tmp)
            for zip_name, shp_name, table_name, where_clause in SHAPEFILE_LOAD_SPECS:
                _load_shapefile_ogr2ogr(
                    settings,
                    settings.raw_data_dir / zip_name,
                    shp_name,
                    table_name,
                    where_clause,
                    work_dir,
                )

        _copy_csv_to_table(
            conn,
            settings.raw_data_dir / "Pedestrian Network Data - 4326.csv",
            (
                "COPY raw.pedestrian_network (_id, objectid, road_type, sidewalk_code, "
                "sidewalk_description, crosswalk, crosswalk_type, px, px_type, length, geometry) "
                "FROM STDIN WITH (FORMAT csv, HEADER true)"
            ),
            encoding="utf-8",
        )
        _copy_csv_to_table(
            conn,
            settings.raw_data_dir / "svc_raw_data_volume_2020_2024.csv",
            (
                "COPY raw.traffic_volume (id, count_id, location_name, longitude, latitude, "
                "centreline_id, time_start, time_end, direction, volume_15min) "
                "FROM STDIN WITH (FORMAT csv, HEADER true)"
            ),
            encoding="utf-8",
        )
        _copy_csv_to_table(
            conn,
            settings.raw_data_dir / "neighbourhood-profiles-2021-158-model(hd2021_census_profile).csv",
            "COPY raw.profiles_wide FROM STDIN WITH (FORMAT csv, HEADER true)",
            encoding="cp1252",
        )

        # Stage 03: Transform raw -> core + spatial/relational indexes
        for script in sorted((sql_dir / "03_core").glob("*.sql")):
            _run_sql_file(conn, script)

        # Stage 04: Analytics views
        _run_sql_file(conn, sql_dir / "04_analytics" / "01_views.sql")

        # Stage 05: Automated SQL QA assertions (raises on CRITICAL failure)
        _run_sql_file(conn, sql_dir / "05_validation" / "01_data_quality_checks.sql")

        # Stage 07: Web export views
        _run_sql_file(conn, sql_dir / "07_exports" / "01_export_views.sql")

        # Export validated CSV, JSON, and GeoJSON directly from PostgreSQL
        csv_dir = settings.processed_dir / "csv"
        json_dir = settings.processed_dir / "json"
        geojson_dir = settings.processed_dir / "geojson"
        for directory in (csv_dir, json_dir, geojson_dir):
            directory.mkdir(parents=True, exist_ok=True)

        with conn.cursor() as cur:
            cur.execute("SELECT geojson FROM analytics.v_neighbourhoods_geojson;")
            geojson_obj = cur.fetchone()[0]
            (geojson_dir / "toronto_neighbourhoods.geojson").write_text(
                json.dumps(geojson_obj, separators=(",", ":")),
                encoding="utf-8",
            )

            cur.execute(
                "SELECT check_name, category, passed, observed, expected, severity "
                "FROM qa.validation_results ORDER BY check_id;"
            )
            qa_rows = cur.fetchall()

        return {
            "status": "ok",
            "qa_checks_passed": sum(1 for row in qa_rows if row[2]),
            "qa_checks_total": len(qa_rows),
        }


def run_explain_benchmarks(settings: Settings) -> list[dict[str, Any]]:
    """Run EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) benchmarks against live PostGIS."""
    psycopg = _import_psycopg()
    benchmarks = [
        (
            "S2_road_neighbourhood_clip",
            """
            SELECT n.neighbourhood_id,
                   SUM(ST_Length(ST_Intersection(n.geom, r.geom))) / 1000.0 AS road_km
            FROM core.neighbourhoods AS n
            INNER JOIN core.centreline AS r ON ST_Intersects(n.geom, r.geom)
            INNER JOIN core.road_feature_classes AS fc ON fc.feature_code = r.feature_code
            WHERE fc.is_vehicular_road
            GROUP BY n.neighbourhood_id
            """,
        ),
        (
            "S3_interior_signals_st_within",
            """
            SELECT n.neighbourhood_id, COUNT(s.signal_record_id) AS signals_interior
            FROM core.neighbourhoods AS n
            LEFT JOIN core.traffic_signals AS s ON ST_Within(s.geom, n.geom)
            GROUP BY n.neighbourhood_id
            """,
        ),
        (
            "S4_pedestrian_signal_25m_dwithin",
            """
            SELECT COUNT(*) FILTER (WHERE ST_DWithin(p.geom, s.geom, 25.0)) AS within_25_m,
                   COUNT(*) FILTER (WHERE NOT ST_DWithin(p.geom, s.geom, 25.0)) AS beyond_25_m
            FROM core.pedestrian_network AS p
            INNER JOIN core.traffic_signals AS s USING (signal_record_id)
            """,
        ),
        (
            "J1_neighbourhood_collision_aggregation",
            """
            SELECT n.neighbourhood_id, n.neighbourhood_name, p.population,
                   COUNT(c.event_id) AS injury_or_fatal_events,
                   COUNT(c.event_id) FILTER (WHERE c.is_injury) AS injury_events,
                   COUNT(c.event_id) FILTER (WHERE c.is_fatal) AS fatal_events
            FROM core.neighbourhoods AS n
            LEFT JOIN core.neighbourhood_profiles AS p USING (neighbourhood_id)
            LEFT JOIN analytics.v_injury_fatal_collisions AS c USING (neighbourhood_id)
            GROUP BY n.neighbourhood_id, n.neighbourhood_name, p.population
            ORDER BY injury_events DESC, n.neighbourhood_id
            """,
        ),
    ]

    results: list[dict[str, Any]] = []
    with psycopg.connect(settings.pg_conninfo) as conn:
        for name, query in benchmarks:
            entry: dict[str, Any] = {"query": name}
            for mode, enable in (("indexed", "on"), ("seq_scan_baseline", "off")):
                with conn.cursor() as cur:
                    cur.execute(f"SET LOCAL enable_indexscan = {enable};")
                    cur.execute(f"SET LOCAL enable_bitmapscan = {enable};")
                    cur.execute(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {query}")
                    plan = cur.fetchone()[0][0]
                    entry[mode] = {
                        "execution_time_ms": round(plan["Execution Time"], 2),
                        "planning_time_ms": round(plan["Planning Time"], 2),
                        "shared_hit_blocks": plan["Plan"].get("Shared Hit Blocks", 0),
                        "shared_read_blocks": plan["Plan"].get("Shared Read Blocks", 0),
                    }
                conn.rollback()
            indexed_ms = entry["indexed"]["execution_time_ms"]
            baseline_ms = entry["seq_scan_baseline"]["execution_time_ms"]
            entry["speedup_ratio"] = round(baseline_ms / indexed_ms, 2) if indexed_ms > 0 else None
            results.append(entry)

    return results

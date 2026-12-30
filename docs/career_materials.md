# Employer-Facing Project Descriptions & Attribution Guide

> **Integrity Standard**: Every metric below is verified directly against the raw Open Data Toronto / TPS source archives (`data/manifest.json`) and automated tests (`tests/test_data_integrity.py`). Original GGR381 group collaboration is distinguished transparently from Brad's verified individual contributions and independent post-course engineering upgrades.

---

## 1. Transparent Attribution Matrix

| Scope | What Belongs Here |
| --- | --- |
| **Original GGR381 Group Project (University of Toronto)** | Initial research question scoping, selection of 7 Toronto Open Data / TPS layers, collaborative coursework design of the `core` relational/spatial analysis (`A1–A2`, `S1–S4`, `J1–J2`, `Q1–Q5`), and group report deliverables. |
| **Verified Individual Contributions (from Project Artifacts)** | QGIS cartographic project authoring (`Toronto_Collision_Map.qgz` / `Toronto_Collision_Maps_Editable.qgz` saved under `bradramnarinesingh`), database/pipeline setup, and verification of spatial outputs. *(Confirm and expand with any additional specific modules you solely authored during GGR381 before putting on your résumé.)* |
| **Independent Portfolio Engineering (New in This Repo)** | Full refactoring from a monolithic Unix-only SQL script into a 7-stage idempotent PostgreSQL 16 / PostGIS 3.4 pipeline; schema normalization (`core.road_feature_classes`, typed `TIMESTAMP` & `BOOLEAN` fields, generated severity columns removing `raw.*` leakage in `Q2`/`Q5`); pre-ETL GiST index ordering fix + 7 B-tree/partial FK indexes; cross-platform Python ETL & CLI; Docker Compose + GitHub Actions CI with live PostGIS integration tests; automated 13-check data-quality and security-audit suites; `EXPLAIN ANALYZE` benchmark scripts; and an 85.7% GeoJSON compression pipeline (1.47 MB → 206 KB) with typed JSON exports for Next.js integration. |

---

## 2. Résumé Bullet Variants

### Variant A — Data Engineering / Database Architecture Focus
**Toronto Road Safety Analytics** | *PostgreSQL, PostGIS, Python, GDAL, Docker, GitHub Actions*
- Architected a reproducible 7-stage PostgreSQL/PostGIS spatial ETL pipeline ingesting 7 City of Toronto & Toronto Police Service open datasets (~1.01M source records across 841K collision records, 64K road segments, 87K pedestrian features, 17.5K traffic counts, and 158 census profiles) into an 8-table `EPSG:26917` relational schema.
- Eliminated `raw.*` schema leakage and ETL bottlenecks by normalizing road feature taxonomies, replacing text timestamps with typed `TIMESTAMP` intervals and generated severity flags, reordering pre-ETL GiST spatial index creation, and adding 7 B-tree/partial foreign-key indexes.
- Built a Python CLI, 13-check automated SQL/Python data-quality validation suite, `EXPLAIN (ANALYZE, BUFFERS)` benchmark harness, Docker Compose stack, and GitHub Actions CI running live PostGIS 16 integration tests.
- Optimized neighbourhood GeoJSON exports by **85.7%** (1.47 MB / 46.5K vertices → 206 KB / 5.0K vertices) via Douglas-Peucker simplification and coordinate rounding to power interactive Next.js choropleth maps and normalized collision-rate analytics.

### Variant B — Software Engineering / Full-Stack Data Focus
**Toronto Road Safety Analytics** | *Python, SQL, PostgreSQL/PostGIS, Docker, TypeScript/Next.js Data Pipeline*
- Refactored a University of Toronto spatial database group project into a modular, containerized analytics platform analyzing 6,020 pedestrian-involved collisions (4,416 injury/fatal events) across all 158 Toronto neighbourhoods (2022–2025).
- Engineered a cross-platform Python ETL and validation framework with SHA-256 dataset verification, automated secret scanning, SQL pipeline audits, and live PostGIS container CI in GitHub Actions.
- Produced validated CSV, typed JSON, and lightweight WGS84 GeoJSON (206 KB) exports exposing annual/seasonal trends and multi-denominator spatial rankings (per road km, pedestrian-network km, and 1,000 residents) for consumption in a Next.js portfolio web application.

### Variant C — GIS / Data Analytics Focus
**Toronto Road Safety Analytics** | *PostGIS, SQL, QGIS, Python, Spatial Statistics*
- Analyzed 4,416 pedestrian-involved injury/fatal collision events across 158 Toronto neighbourhoods (2022–2025) using PostGIS metric spatial operations (`ST_Covers`, `ST_Within`, `ST_Intersects`, `ST_Intersection`, `ST_DWithin`) in NAD83 / UTM 17N (`EPSG:26917`).
- Demonstrated how spatial normalization transforms hotspot prioritization: **Wexford/Maryvale** ranked #1 in raw injury counts (92) but dropped to #40 per road km, whereas **Yonge-Bay Corridor** rose from #6 raw to **#1 across all three normalized metrics** (3.827 per road km, 2.265 per pedestrian-network km, 5.299 per 1,000 residents).
- Audited geographic data quality, quantifying that 16.03% (669/4,174) of privacy-offset TPS coordinates fall outside their published `HOOD_158` polygons and documenting why intersection-vs-midblock crash attribution cannot be validly inferred from offset coordinates.

---

## 3. LinkedIn Project Entry

**Title**: Toronto Road Safety Analytics — Spatial Data Pipeline & PostGIS Analytics Platform
**Description**:
Transformed a University of Toronto GGR381 spatial database group project into a production-style PostgreSQL/PostGIS data engineering and geospatial analytics platform analyzing pedestrian-involved motor vehicle collisions across all 158 Toronto neighbourhoods (2022–2025).

Key engineering work I built independently for the portfolio release:
• Designed an idempotent, 7-stage SQL & Python ETL pipeline unifying 7 public datasets (Toronto Police Service Collisions, City of Toronto Neighbourhoods, Centreline v2, Traffic Signals, Pedestrian Network, 2021 Census Profiles, and sampled Midblock Traffic Volumes) in EPSG:26917.
• Normalized the relational schema (8 tables, 6 foreign keys, CHECK constraints, generated severity columns, typed timestamps) and added 6 GiST spatial + 7 B-tree/partial indexes alongside EXPLAIN ANALYZE benchmark scripts.
• Containerized the stack with Docker Compose (`postgis/postgis:16-3.4`) and automated data-quality assertions, secret scanning, and live PostGIS integration testing via GitHub Actions CI.
• Built a pure-Python GeoJSON optimization pipeline cutting map payload size by 85.7% (1.47 MB → 206 KB) while enriching all 158 polygons with multi-denominator normalized safety metrics for Next.js visualization.

Verified headline insight: Raw counts highlight large suburban neighbourhoods (Wexford/Maryvale #1 with 92 injury events), while normalizing by clipped road length, pedestrian network length, and resident population shifts the #1 hotspot to downtown's Yonge-Bay Corridor across all three denominators.

---

## 4. GitHub Repository Metadata

- **Repository Name**: `toronto-road-safety-analytics`
- **Short Description** (≤ 160 chars):
  `PostgreSQL/PostGIS spatial ETL pipeline, automated QA, and web-ready geospatial analytics for Toronto pedestrian road safety (2022–2025).`
- **Suggested Topics**:
  `postgresql`, `postgis`, `gis`, `data-engineering`, `etl`, `python`, `sql`, `docker`, `geojson`, `toronto-open-data`, `road-safety`, `spatial-analysis`

---

## 5. Portfolio Website Card Copy (for `brad-portfolio/lib/data.ts`)

- **Title**: `Toronto Road Safety Analytics`
- **Description** (~260 chars, matching existing card cadence in `lib/data.ts`):
  `Engineered a reproducible PostgreSQL/PostGIS spatial ETL pipeline analyzing 4,416 pedestrian injury/fatal collisions across 158 Toronto neighbourhoods (2022–2025), complete with Docker, automated QA validation, and 206 KB web GeoJSON exports.`
- **Tech Tags**:
  `["PostgreSQL", "PostGIS", "Python", "Docker", "GeoJSON"]`

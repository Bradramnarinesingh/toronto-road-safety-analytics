# Career Materials — Résumé, LinkedIn, GitHub & Portfolio Copy

Every technical claim and metric below is verified directly against the codebase, raw Open Data Toronto / Toronto Police Service datasets (`1,013,026` source records), and automated validation checks. Use the role-specific bullets that best align with each application.

---

## 1. Résumé Bullets by Target Role

### Software Engineering
**Toronto Road Safety Analytics** | *Python, PostgreSQL, PostGIS, SQL, Docker, GitHub Actions*
- Engineered a cross-platform Python CLI and 7-stage SQL data platform integrating 1.01M municipal and police records across seven open datasets into a normalized PostGIS database analyzing 6,020 pedestrian-involved collisions across 158 Toronto neighbourhoods (2022–2025).
- Built automated test and quality-assurance pipelines covering SHA-256 dataset verification, 13 relational/spatial reconciliation assertions, SQL static audits, secret scanning, and live PostGIS 16 integration tests in GitHub Actions.
- Implemented a pure-Python Douglas-Peucker polygon optimizer with closed-ring preservation and precision rounding, cutting neighbourhood GeoJSON payload size by **85.7%** (1.47 MB / 46.5K vertices → 206 KB / 5.0K vertices) for fast web rendering.

### Data Engineering
**Toronto Road Safety Analytics** | *PostgreSQL, PostGIS, Python, GDAL (`ogr2ogr`), Docker Compose, CI/CD*
- Architected an idempotent 7-stage PostgreSQL/PostGIS ETL pipeline (`raw` → `core` → `analytics` → `qa`) unifying 1.01M source records across four shapefiles and three CSV datasets (841K collision logs, 87K pedestrian features, 64K road segments, 17.5K traffic counts, and 158 census profiles).
- Enforced strict schema contracts with typed `TIMESTAMP` intervals, stored generated severity columns, explicit `EPSG:26917` geometry subtypes, and `ST_IsValid`/`ST_MakeValid` checks, eliminating `raw` schema dependencies across all analytical views.
- Containerized the database and ETL workflow with Docker Compose (`postgis/postgis:16-3.4`) and built automated data-quality assertions plus `EXPLAIN (ANALYZE, BUFFERS)` query benchmark scripts.

### Full-Stack Development
**Toronto Road Safety Analytics** | *TypeScript/Next.js Data Pipeline, Python, PostgreSQL/PostGIS, GeoJSON, Docker*
- Designed an end-to-end geospatial analytics backend and static export pipeline delivering typed JSON (`overview`, `trends`, `neighbourhoods`, `comparison`, `quality_audit`) and a 206 KB RFC 7946 GeoJSON (~327 KB total payload) for zero-backend Next.js 16 consumption.
- Compressed Toronto's 158-neighbourhood boundary map by **85.7%** (46,564 → 5,045 vertices) while embedding 20 analytical attributes per feature to power interactive choropleth metric switching, multi-year sparklines, and side-by-side neighbourhood comparisons.
- Automated schema validation, WGS84 bounding-box checks, and payload-budget tests in GitHub Actions alongside a Dockerized PostgreSQL/PostGIS stack.

### Database Development
**Toronto Road Safety Analytics** | *PostgreSQL 16, PostGIS 3.4, Relational Modelling, GiST & B-tree Indexing, SQL*
- Designed an 8-table normalized spatial database (`8` primary keys, `6` foreign keys, `CHECK` constraints, `core.road_feature_classes` lookup taxonomy, and stored generated flags) enforcing referential and domain integrity across 6,020 collision events and 154K infrastructure features.
- Designed an indexing strategy combining **6 GiST spatial indexes** (ordering `neighbourhoods` GiST creation ahead of Stage 03 `ST_Covers` signal assignment) with **7 B-tree and partial indexes**, including a partial FK index on `pedestrian_network` 95.8% smaller than a full-table index.
- Authored reusable analytical views, a persistent SQL QA assertion table (`qa.validation_results`), and an executable `EXPLAIN (ANALYZE, BUFFERS)` harness benchmarking indexed plans against sequential-scan baselines.

### Data Analytics
**Toronto Road Safety Analytics** | *SQL, PostgreSQL/PostGIS, Python, QGIS, Geospatial & Statistical Analysis*
- Analyzed 6,020 pedestrian-involved motor vehicle collisions (4,416 injury/fatal events) across all 158 Toronto neighbourhoods (2022–2025), identifying a **+19.74%** increase in injury events from 2022 to 2025 and a sharp Q4 seasonal peak (34.1% of annual events in October–December).
- Demonstrated how spatial and demographic normalization changes road-safety prioritization: **Wexford/Maryvale** ranked #1 in raw injury count (92) but #40 per road km, whereas **Yonge-Bay Corridor** shifted from #6 raw to **#1 across all three normalized metrics** (3.827 per road km, 2.265 per pedestrian-network km, 5.299 per 1,000 residents).
- Audited geographic data quality using spatial predicates, quantifying that 16.03% (669/4,174) of privacy-offset police coordinates fall outside their coded polygons and ensuring methodological transparency around unresolved location attributes.

### Geospatial Data Engineering
**Toronto Road Safety Analytics** | *PostGIS, GDAL (`ogr2ogr`), QGIS, Python, EPSG:26917 / WGS84, GeoJSON*
- Built a reproducible PostGIS geospatial ETL pipeline ingesting four vector shapefiles and embedded-GeoJSON CSV layers, reprojecting all five spatial layers into NAD83 / UTM zone 17N (`EPSG:26917`) for accurate metric length and proximity operations.
- Implemented metric spatial joins and QA audits (`ST_Covers`, `ST_Within`, `ST_Intersects`, `ST_Intersection`, `ST_DWithin` at 25 m) across 158 polygons, 64,382 centreline segments, 87,105 pedestrian features, and 2,563 traffic signals.
- Developed both SQL (`ST_SimplifyPreserveTopology`) and pure-Python Douglas-Peucker web export pipelines reducing WGS84 neighbourhood GeoJSON payloads by **85.7%** while validating strict RFC 7946 and Toronto bounding-box compliance.

---

## 2. LinkedIn Project Description

**Title:** Toronto Road Safety Analytics — Spatial Data Platform & PostGIS Pipeline

**Description:**
Built and expanded a reproducible PostgreSQL/PostGIS spatial data platform analyzing 6,020 pedestrian-involved motor vehicle collisions (4,416 injury or fatal events) across all 158 Toronto neighbourhoods from 2022 to 2025.

Key engineering highlights:
• Integrated 1.01M source records across seven City of Toronto and Toronto Police Service open datasets into an 8-table normalized `EPSG:26917` schema using a 7-stage SQL and Python ETL pipeline (`ogr2ogr` + `psycopg COPY`).
• Designed 6 GiST spatial indexes and 7 B-tree/partial indexes (including pre-ETL spatial indexing for signal assignment and a 95.8%-smaller partial FK index on pedestrian-network records), paired with an `EXPLAIN (ANALYZE, BUFFERS)` benchmark suite.
• Containerized the stack with Docker Compose (`postgis/postgis:16-3.4`) and configured GitHub Actions CI for automated data-quality validation (13 deterministic checks), secret scanning, and live PostGIS integration tests.
• Engineered a GeoJSON optimization pipeline that reduced neighbourhood boundary payloads by 85.7% (1.47 MB → 206 KB) while embedding multi-denominator normalized collision metrics for interactive Next.js visualization.

Key finding: Raw counts highlight geographically large neighbourhoods (Wexford/Maryvale #1 with 92 injury events), whereas normalizing by clipped road kilometres, pedestrian-network kilometres, and resident population shifts the #1 concentration to Yonge-Bay Corridor across all three denominators.

*(Originally developed in collaboration with University of Toronto peers and further developed and maintained independently.)*

---

## 3. GitHub Repository Metadata

- **Repository Name:** `toronto-road-safety-analytics`
- **Short Description** (≤ 160 characters):
  `PostgreSQL/PostGIS spatial data platform, modular Python/SQL ETL, automated QA, and lightweight GeoJSON analytics for Toronto road safety (2022–2025).`
- **Topics:**
  `postgresql`, `postgis`, `gis`, `data-engineering`, `etl`, `python`, `sql`, `docker`, `geojson`, `toronto-open-data`, `road-safety`, `spatial-analysis`

---

## 4. Portfolio Website Project Description (`brad-portfolio/lib/data.ts`)

- **Title:** `Toronto Road Safety Analytics`
- **Short Card Description:**
  `Spatial data platform and PostgreSQL/PostGIS pipeline analyzing 6,020 pedestrian-involved collisions across 158 Toronto neighbourhoods (2022–2025), with automated QA, Docker reproducibility, and 206 KB web GeoJSON exports.`
- **Tech Stack Tags:**
  `["PostgreSQL", "PostGIS", "Python", "Docker", "GeoJSON"]`

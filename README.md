# Toronto Road Safety Analytics

A reproducible PostgreSQL/PostGIS spatial data platform and analytics pipeline examining pedestrian-involved motor vehicle collisions across all 158 City of Toronto neighbourhoods from 2022 to 2025.

**Stack:** PostgreSQL 16 · PostGIS 3.4 · Python 3.12 · GDAL (`ogr2ogr`) · Docker Compose · GitHub Actions · GeoJSON / JSON (Next.js-ready)

---

## Overview

Raw collision totals often distort urban road-safety prioritization because geographically large suburban neighbourhoods contain far more road kilometres and residents than compact downtown corridors.

**Toronto Road Safety Analytics** integrates **1,013,026 source records** across seven public municipal and police datasets into a normalized, spatially indexed PostGIS database (`EPSG:26917`). The platform quantifies annual and seasonal collision trends, audits coordinate and infrastructure linkage quality, and compares raw hotspot rankings against three normalized spatial and demographic denominators: **vehicular road kilometres**, **pedestrian-network kilometres**, and **1,000 residents**.

### Core Capabilities

- **Relational & Spatial Database Architecture**: 8 normalized tables in `EPSG:26917` (NAD83 / UTM zone 17N) with strict geometry subtypes, 6 foreign keys, `CHECK` constraints, typed `TIMESTAMP` intervals, and stored generated severity flags.
- **Modular SQL & Python ETL**: 7-stage idempotent SQL pipeline (`raw` → `core` → `analytics` → `qa`) orchestrated by a cross-platform Python CLI with SHA-256 dataset verification (`data/manifest.json`) and `ogr2ogr` / `COPY` ingestion.
- **Spatial & Relational Indexing**: 6 GiST spatial indexes and 7 B-tree/partial indexes designed for metric spatial joins (`ST_Covers`, `ST_Within`, `ST_Intersects`, `ST_Intersection`, `ST_DWithin`) and analytical aggregations.
- **Automated Quality Validation & CI**: 13 deterministic SQL and Python data-quality assertions, automated secret scanning, `EXPLAIN (ANALYZE, BUFFERS)` benchmark scripts, Docker Compose reproducibility, and GitHub Actions CI running live PostGIS 16 integration tests.
- **Web-Ready Geospatial Exports**: Validated CSVs, typed JSON payloads, and a **206 KB** simplified WGS84 GeoJSON (85.7% smaller than the 1.47 MB raw export) engineered for interactive Next.js mapping and charting.

---

## Key Verified Findings (2022–2025)

- **6,020** reported pedestrian-involved collisions across all severities, including **4,416** injury-or-fatal events (**4,323** injury-flagged, **94** fatal, and **1** event carrying both flags; **1.56%** fatal share of all reported pedestrian collisions).
- **+19.74% growth in injury collisions** from 2022 (**922**) to 2025 (**1,104**), peaking in 2024 (**1,173**).
- **Pronounced Q4 seasonality**: October–December account for **1,507** injury-or-fatal events (**34.1%** of the four-year total, peaking at **550** in December versus **291** in May), aligning with reduced evening-commute daylight.
- **Spatial normalization reverses hotspot rankings**:
  - **Wexford/Maryvale** ranks **#1** by raw injury count (**92** injury, **3** fatal) but drops to **#40** per vehicular road kilometre (**0.920/km**) and **#37** per pedestrian-network kilometre (**0.757/km**).
  - **Yonge-Bay Corridor** moves from **#6** by raw count (**67**) to **#1 across all three normalized denominators**: **3.827** per road km, **2.265** per pedestrian-network km, and **5.299** per 1,000 residents.
  - **West Humber-Clairville** drops **129 places** after road-length normalization (**#2 → #131**), while **North Toronto** climbs **126 places** (**#128 → #2**).
- **Coordinate privacy audit (`S1`)**: Using `ST_Covers`, **669 of 4,174** linked collision points (**16.03%**) fall outside their published `HOOD_158` polygon due to Toronto Police Service intersection-offset privacy rules, while **242** events (**5.48%**) carry code `NSA` with zero coordinates.

![Raw Counts vs Road-Network Normalization Choropleth](docs/assets/toronto_raw_vs_normalized_map.svg)

---

## System Architecture & Data Model

![Architecture Diagram](docs/assets/architecture_diagram.svg)

![Entity-Relationship Diagram](docs/assets/erd_diagram.svg)

- Architecture & technical decision records: [docs/architecture.md](docs/architecture.md)
- Interactive Mermaid ERD & relational modelling: [docs/erd.md](docs/erd.md)
- Complete table and export schema reference: [docs/data_dictionary.md](docs/data_dictionary.md)

---

## Engineering Design and Optimizations

| Area | Design Decision | Engineering Rationale & Outcome |
| --- | --- | --- |
| **Schema Separation (`raw` → `core` → `analytics`)** | Retain all 6,020 deduplicated 2022–2025 pedestrian events in `core.traffic_collisions` with stored generated columns (`is_fatal`, `is_injury_or_fatal`) and store typed `TIMESTAMP` + `Point(26917)` geometries in `core.traffic_volume`. | Eliminates `raw.*` dependencies across all analytical views and queries (`A1–A2`, `S1–S4`, `J1–J2`, `Q1–Q5`), enforces interval integrity (`time_end >= time_start`), and is verified automatically in CI. |
| **Reference Normalization & Strict Geometry Types** | Model Toronto Centreline feature codes in `core.road_feature_classes` (26 classes with `is_vehicular_road`) and enforce explicit `MultiPolygon`, `MultiLineString`, and `Point` subtypes in `EPSG:26917` with `ST_IsValid`/`ST_MakeValid` guards. | Replaces undocumented integer filters with an auditable foreign key, prevents mixed-geometry anomalies, and guarantees accurate metric length and distance calculations. |
| **Index Ordering & Selective Indexing** | Build `idx_neighbourhoods_geom` (GiST) and `ANALYZE` immediately after loading polygons, followed by 5 additional GiST indexes and 7 B-tree/partial indexes on foreign keys and filter predicates. | Enables R-tree bounding-box pruning during Stage 03 signal-to-neighbourhood `ST_Covers` assignment and reduces the `pedestrian_network(signal_record_id)` index footprint by **95.8%** via a partial index (`WHERE signal_record_id IS NOT NULL`). |
| **Modular Cross-Platform Pipeline** | Organize DDL, staging, transformations, analytics, validation, benchmarking, and exports into 7 numbered SQL stages orchestrated by a standard-library Python CLI (`ogr2ogr` + `psycopg COPY`). | Runs reproducibly across Linux, macOS, Windows, Docker Compose, and GitHub Actions without OS-specific shell commands or hardcoded database credentials. |
| **Automated QA & Security Guardrails** | Persist 13 deterministic relational, spatial, and cross-table reconciliation assertions in `qa.validation_results` alongside Python export validators and automated secret scanning. | Fails builds immediately on count drift, invalid geometries, out-of-bounds coordinates, or accidental credential exposure. |
| **Web GeoJSON Optimization** | Apply Douglas-Peucker polygon simplification with ring-closure preservation and 5-decimal WGS84 rounding (~1.1 m precision) while embedding all 20 neighbourhood metrics per feature. | Compresses the map payload by **85.7%** (**1,474,161 bytes / 46,564 vertices → 210,908 bytes / 5,045 vertices**) for sub-second client rendering in Next.js. |

---

## Verified Analytical Results

### Annual Collision Summary (`A1`, `Q1`, `Q2`)

| Year | All Pedestrian Events | Injury or Fatal | Injury Flag | Fatal Events | Unassigned (`NSA`) | Fatal % (All) | Fatal % (Inj/Fatal) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2022 | 1,271 | 942 | 922 | 21 | 69 | 1.65% | 2.23% |
| 2023 | 1,522 | 1,153 | 1,124 | 29 | 58 | 1.91% | 2.52% |
| 2024 | 1,632 | 1,196 | 1,173 | 23 | 60 | 1.41% | 1.92% |
| 2025 | 1,595 | 1,125 | 1,104 | 21 | 55 | 1.32% | 1.87% |
| **Total** | **6,020** | **4,416** | **4,323** | **94** | **242** | **1.56%** | **2.13%** |

*Outcome overlap (`A2`): 4,322 injury-only, 93 fatal-only, and 1 event carrying both flags (`4,323 + 94 - 1 = 4,416`).*

### Neighbourhood Rankings: Raw Count vs. Normalized Rates (`Q4`)

| Neighbourhood | Raw Injury Count | Raw Rank | Vehicular Road km | Rank / Road km | Rank / Ped. Net. km | Rank / 1,000 Residents |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Wexford/Maryvale** | 92 | #1 | 100.004 | #40 (0.920) | #37 (0.757) | #5 (3.246) |
| **West Humber-Clairville** | 80 | #2 | 235.462 | #131 (0.340) | #115 (0.345) | #17 (2.402) |
| **York University Heights** | 76 | #3 | 88.923 | #42 (0.855) | #61 (0.564) | #12 (2.690) |
| **Yonge-Bay Corridor** | 67 | #6 | 17.509 | **#1 (3.827)** | **#1 (2.265)** | **#1 (5.299)** |
| **North Toronto** | 13 | #128 | 3.634 | **#2 (3.578)** | **#2 (2.099)** | #130 (0.818) |
| **Beechborough-Greenbrook** | 18 | #100 | 16.817 | #31 (1.070) | #34 (0.786) | #8 (2.875) |

### Top 10 vs. Remaining 148 Neighbourhoods (`Q5`)

| Group | Neighbourhoods | Linked Injury Events | Mean Population (2021) | Mean Share Aged 65+ | Mean of Median HH Income (2020) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Top 10 (Raw Injury)** | 10 | 679 (16.62%) | 25,265 | 15.46% | CAD 80,000 |
| **Other Neighbourhoods** | 148 | 3,407 (83.38%) | 16,950 | 16.81% | CAD 89,575 |

### Spatial Distribution: Injury vs. Fatal Events (QGIS Cartographic Export)

![QGIS Injury and Fatal Maps](docs/assets/qgis_injury_fatal_maps.png)

---

## Quickstart & Reproducibility

### 1. Run Data Validation & Automated Tests Locally

```bash
git clone https://github.com/Bradramnarinesingh/toronto-road-safety-analytics.git
cd toronto-road-safety-analytics

# Validate all processed CSV, JSON, and GeoJSON exports (13 checks)
PYTHONPATH=src python3 -m toronto_road_safety validate

# Run data integrity, GeoJSON, SQL audit, and security test suites
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

### 2. Run the Full PostgreSQL 16 + PostGIS 3.4 Pipeline via Docker

1. Download the seven public datasets listed in [data/manifest.json](data/manifest.json) into `data/raw/`.
2. Copy `.env.example` to `.env` and set local database credentials.
3. Verify source checksums, build the database, execute QA assertions, and run `EXPLAIN ANALYZE` benchmarks:

```bash
cp .env.example .env
make verify-raw     # Verifies SHA-256 checksums for all 7 source datasets
make up             # Starts PostgreSQL 16 + PostGIS 3.4 container
make etl            # Runs Stages 01–07 (raw -> core -> analytics -> qa -> exports)
make benchmark      # Runs EXPLAIN (ANALYZE, BUFFERS) GiST vs sequential-scan benchmarks
make test           # Runs automated test suite
```

---

## Query Performance Analysis

Indexing design and the live `EXPLAIN (ANALYZE, BUFFERS)` benchmark harness are documented in [docs/performance.md](docs/performance.md) and implemented in [sql/06_performance/01_explain_analyze.sql](sql/06_performance/01_explain_analyze.sql). The suite benchmarks `S2` (road clipping), `S3` (`ST_Within` signal counts), `S4` (`ST_DWithin` 25 m PX audit), and `J1` (neighbourhood aggregation) with GiST/B-tree indexes enabled versus sequential-scan baselines.

---

## Methodological Scope & Limitations

1. **Event-level flags, not casualty roles**: TPS records flag pedestrian involvement, event-level injury, and fatality count, without identifying which road user was injured or killed.
2. **Intersection vs. midblock location class is unavailable**: Public TPS collision records omit an event-level intersection/midblock classification and offset coordinates toward nearby intersections for privacy. Buffering offset points against roads or signals would measure the geocoding offset rather than true crash geometry.
3. **Concentration ratios do not measure trip exposure**: Normalizing by road length, pedestrian-network length, or 2021 Census resident population captures spatial concentration rather than pedestrian volume or per-trip risk; downtown corridors carry substantial non-resident foot traffic.
4. **Shared-boundary line clipping**: Centreline and pedestrian segments running along shared neighbourhood borders can contribute to both adjoining polygons during `ST_Intersection`; neighbourhood totals should not be summed to estimate citywide network length.
5. **Contextual traffic-volume sampling**: The midblock traffic-volume extract (`17,568` 15-minute observations across `27` roads and `40` sessions) spans April 2021 – August 18, 2022 and provides sampling coverage context (`J2`) rather than a citywide 2022–2025 exposure denominator.

---

## Repository Structure

```text
├── .github/workflows/ci.yml      # Export validation, SQL audit, security scan & live PostGIS 16 CI
├── data/
│   ├── manifest.json             # SHA-256 dataset manifest & City of Toronto / TPS source URLs
│   └── processed/                # Validated CSV (6), JSON (5), and 206 KB GeoJSON (1) exports
├── docs/                         # Architecture, ERD, Data Dictionary, Performance, Security & Next.js Guide
├── sql/                          # 7-stage PostgreSQL/PostGIS pipeline (01_schema .. 07_exports)
├── src/toronto_road_safety/      # Python ETL orchestrator, GeoJSON optimizer, QA validator & CLI
├── tests/                        # Data integrity, GeoJSON, SQL audit, security & PostGIS integration tests
├── docker-compose.yml            # PostgreSQL 16 + PostGIS 3.4 & Python/GDAL pipeline stack
├── Dockerfile                    # Reproducible ETL container
└── Makefile                      # Local build, validation, benchmark & test targets
```

### Additional Documentation

- [docs/architecture.md](docs/architecture.md) — System architecture and engineering decision records
- [docs/erd.md](docs/erd.md) — Entity-relationship diagram and relational modelling details
- [docs/data_dictionary.md](docs/data_dictionary.md) — Schema and export field specifications
- [docs/performance.md](docs/performance.md) — Spatial/relational indexing strategy and `EXPLAIN ANALYZE` benchmarks
- [docs/portfolio_integration.md](docs/portfolio_integration.md) — Next.js TypeScript integration guide for interactive mapping and analytics
- [docs/security_and_licensing.md](docs/security_and_licensing.md) — Security practices and open-data licensing
- [docs/career_materials.md](docs/career_materials.md) — Role-tailored résumé, LinkedIn, and portfolio descriptions

---

## Acknowledgements & Licensing

Originally developed in collaboration with fellow University of Toronto students as part of the GGR381 Spatial Databases course. Further developed and maintained by Brad Ramnarinesingh.

- **Data Licensing**: Contains information licensed under the [Open Government Licence – Toronto](https://open.toronto.ca/open-data-license/) (City of Toronto Open Data and Toronto Police Service Public Safety Data Portal) and the [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/reference/licence) (2021 Census of Population).
- **Code Licence**: Released under the MIT License ([LICENSE](LICENSE)).

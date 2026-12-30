# Toronto Road Safety Analytics

**Reproducible PostgreSQL/PostGIS spatial data pipeline, automated quality validation, and web-ready geospatial analytics analyzing pedestrian-involved motor vehicle collisions across all 158 Toronto neighbourhoods (2022–2025).**

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![PostgreSQL 16 + PostGIS 3.4](https://img.shields.io/badge/PostgreSQL%2016-PostGIS%203.4-336791?logo=postgresql&logoColor=white)
![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![GeoJSON 206 KB](https://img.shields.io/badge/Web%20GeoJSON-206%20KB%20(-85.7%25)-10B981)
![License: MIT + OGL Toronto](https://img.shields.io/badge/License-MIT%20%2B%20OGL--Toronto-slate)

---

## Executive Summary

Raw collision counts alone distort urban road-safety prioritization because large suburban neighbourhoods have far more road kilometres and residents than compact downtown corridors.

**Toronto Road Safety Analytics** integrates seven public municipal and police datasets (~1.01 million source records) into a normalized, spatially indexed PostgreSQL/PostGIS database (`EPSG:26917`) to quantify annual and seasonal collision trends, evaluate spatial data quality, and compare raw hotspot rankings against three spatial and demographic denominators: **vehicular road kilometres**, **pedestrian-network kilometres**, and **1,000 residents**.

### Key Verified Findings (2022–2025)

- **6,020** total reported pedestrian-involved collisions across all severities, including **4,416** injury-or-fatal events (**4,323** injury-flagged, **94** fatal, **1** event carrying both flags; **1.56%** fatal share of all reported pedestrian collisions).
- **+19.74% rise in injury collisions** from 2022 (**922**) to 2025 (**1,104**), peaking in 2024 (**1,173**).
- **Sharp Q4 seasonality**: October–December account for **1,507** injury-or-fatal events (**34.1%** of the 4-year total; peaking at **550** in December vs. **291** in May), reflecting evening-commute darkness overlap.
- **Normalization flips hotspot prioritization**:
  - **Wexford/Maryvale** ranks **#1** by raw injury count (**92** injury, **3** fatal) but drops to **#40** per vehicular road km (**0.920/km**) and **#37** per pedestrian-network km.
  - **Yonge-Bay Corridor** moves from **#6** by raw count (**67**) to **#1 across every normalized denominator**: **3.827** per road km, **2.265** per pedestrian-network km, and **5.299** per 1,000 residents.
  - **West Humber-Clairville** drops **129 places** when normalized by road length (**#2 → #131**), while **North Toronto** climbs **126 places** (**#128 → #2**).
- **Spatial QA transparency**: Using `ST_Covers`, **669 of 4,174** linked collision points (**16.03%**) fall outside their published `HOOD_158` polygon due to Toronto Police Service intersection-offset privacy rules, and **242** events (**5.48%**) carry code `NSA` with zero coordinates.

![Raw Counts vs Road-Network Normalization Choropleth](docs/assets/toronto_raw_vs_normalized_map.svg)

---

## System Architecture

![Architecture Diagram](docs/assets/architecture_diagram.svg)

### Data Model (Updated Core ERD)

![Entity-Relationship Diagram](docs/assets/erd_diagram.svg)

See [docs/architecture.md](docs/architecture.md) for Architectural Decision Records (ADRs) and [docs/erd.md](docs/erd.md) for the interactive Mermaid ERD and schema diff.

---

## Engineering Improvements Over Original Academic Build

This project evolved from a completed University of Toronto GGR381 spatial database group project into a standalone, production-style data engineering portfolio repository. Every structural change fixes a real defect, performance bottleneck, or maintainability gap:

| Category | Original Academic Build (`GGR381`) | Refactored Portfolio Architecture |
| --- | --- | --- |
| **Pipeline modularity** | Single 559-line Unix-only `psql` script with embedded `\!` shell escapes (`mktemp`, `sed`, `cat`, `rm -rf`) | 7 numbered idempotent SQL stages (`sql/01_schema`–`sql/07_exports`) + cross-platform Python ETL orchestrator (`src/toronto_road_safety/`) |
| **Schema integrity** | Generic `geometry(Geometry, 26917)`; shapefile-truncated names (`linear_4`, `linear_5`); text timestamps; undocumented integer feature codes in `Q4` | Explicit `MultiPolygon`/`MultiLineString`/`Point` types + `ST_MakeValid` guard; `linear_name_full`/`legal`; typed `TIMESTAMP` + interval `CHECK`; normalized `core.road_feature_classes` lookup table |
| **Zero `raw.*` leakage** | `Q2` queried `raw.traffic_collisions` and `Q5` joined back to `raw.traffic_volume` | All 6,020 pedestrian events stored in `core.traffic_collisions` with `STORED` generated columns (`is_fatal`, `is_injury_or_fatal`); coordinates & `Point` geom retained in `core.traffic_volume` |
| **Spatial & relational indexing** | 5 GiST indexes built *after* `ST_Covers` signal assignment; 0 B-tree FK/filter indexes | `idx_neighbourhoods_geom` built **before** signal load + 6 GiST indexes + 7 B-tree/partial indexes on FKs, `collision_year`, `feature_code`, and `(road_id, time_start)` |
| **Reproducibility & CI** | Manual Postgres.app / cloud setup; no automated test suite | Docker Compose (`postgis/postgis:16-3.4`), `Dockerfile`, SHA-256 dataset manifest gate, GitHub Actions CI with live PostGIS integration tests & secret scanning |
| **Export quality & web payload** | Raw 1.47 MB GeoJSON (46,564 vertices, 6 properties); WKB hex geometry dumped into `road_volume_coverage.csv` | Clean tabular CSVs + 5 typed JSONs + **206 KB** simplified WGS84 GeoJSON (**-85.7% size**, 5,045 vertices, 20 enriched properties) tailored for Next.js |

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

### Neighbourhood Rankings: Raw Count vs. Spatial & Population Normalization (`Q4`)

| Neighbourhood | Raw Injury Count | Raw Rank | Road km | Rank / Road km | Rank / Ped km | Rank / 1K Residents |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Wexford/Maryvale** | 92 | #1 | 100.004 | #40 (0.920) | #37 (0.757) | #5 (3.246) |
| **West Humber-Clairville** | 80 | #2 | 235.462 | #131 (0.340) | #115 (0.345) | #17 (2.402) |
| **York University Heights** | 76 | #3 | 88.923 | #42 (0.855) | #61 (0.564) | #12 (2.690) |
| **Yonge-Bay Corridor** | 67 | #6 | 17.509 | **#1 (3.827)** | **#1 (2.265)** | **#1 (5.299)** |
| **North Toronto** | 13 | #128 | 3.634 | **#2 (3.578)** | **#2 (2.099)** | #130 (0.818) |
| **Beechborough-Greenbrook** | 18 | #100 | 16.817 | #31 (1.070) | #34 (0.786) | #8 (2.875) |

### Top 10 vs. Other 148 Neighbourhoods (`Q5`)

| Group | Neighbourhoods | Linked Injury Events | Mean Population (2021) | Mean Share Aged 65+ | Mean of Median HH Income (2020) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Top 10 (Raw Injury)** | 10 | 679 (16.62%) | 25,265 | 15.46% | CAD 80,000 |
| **Other Neighbourhoods** | 148 | 3,407 (83.38%) | 16,950 | 16.81% | CAD 89,575 |

### QGIS Cartographic Reference (Injury vs. Fatal Distribution)

![QGIS Injury and Fatal Maps](docs/assets/qgis_injury_fatal_maps.png)

*(Note: See [docs/security_and_licensing.md](docs/security_and_licensing.md) regarding group-project attribution for this QGIS map export prior to public repository release.)*

---

## Quickstart & Reproducibility

### 1. Validate Pre-Built Exports & Run Automated Tests (No Docker Needed)

```bash
git clone <private-repo-url>
cd toronto-road-safety-analytics

# Validate all processed CSV, JSON, and GeoJSON exports (13 checks)
PYTHONPATH=src python3 -m toronto_road_safety validate

# Run unit, GeoJSON, SQL static audit, and security test suites
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

### 2. Run Full PostgreSQL 16 + PostGIS 3.4 Pipeline via Docker

1. Download the 7 open datasets listed in [`data/manifest.json`](data/manifest.json) into `data/raw/`.
2. Copy `.env.example` to `.env` and adjust local password if desired.
3. Verify checksums, run the full PostGIS ETL + SQL QA assertions, and run `EXPLAIN ANALYZE` benchmarks:

```bash
cp .env.example .env
make verify-raw     # Verifies exact SHA-256 checksums for all 7 source datasets
make up             # Starts PostgreSQL 16 + PostGIS 3.4 container
make etl            # Loads raw -> core -> analytics -> qa assertions -> exports
make benchmark      # Runs EXPLAIN (ANALYZE, BUFFERS) GiST vs seq-scan benchmarks
make test           # Runs full test suite
```

---

## Query Performance Analysis

Detailed indexing design and the executable `EXPLAIN (ANALYZE, BUFFERS)` suite are documented in [docs/performance.md](docs/performance.md) and implemented in [`sql/06_performance/01_explain_analyze.sql`](sql/06_performance/01_explain_analyze.sql).

- **6 GiST spatial indexes** + **7 B-tree/partial relational indexes** covering all foreign keys, temporal filters, and the 3,617 PX-linked rows in `core.pedestrian_network` (`WHERE signal_record_id IS NOT NULL`, reducing index footprint by 95.8% vs. indexing all 87,105 rows).
- **Pre-ETL index ordering fix**: `idx_neighbourhoods_geom` is created immediately after loading `core.neighbourhoods` so Stage 03.02 `ST_Covers` traffic-signal assignment uses R-tree bounding-box pruning instead of a sequential `2,563 × 158` polygon scan.

---

## Methodological Limitations & Data Governance

1. **Event-level flags, not casualty identities**: TPS collision records flag pedestrian involvement, event-level injury (`INJURY_COL`), and fatality count (`FATALITIES`), but do not identify which road user was injured or killed.
2. **Intersection vs. midblock location class is unresolved**: TPS public data lacks an event-level intersection/midblock attribute, and published coordinates are privacy-offset toward nearby intersections. Buffering offset coordinates against signals or centreline nodes would measure TPS's offset rule rather than true crash locations.
3. **Concentration ratios ≠ trip exposure**: Normalizing by road km, pedestrian-network km, or 2021 Census resident population measures spatial concentration rather than pedestrian walking volume or risk per trip. Downtown neighbourhoods experience heavy non-resident commuter and visitor foot traffic.
4. **Shared-boundary clipping**: Road and pedestrian lines lying along shared neighbourhood borders can contribute to both adjacent polygons in `ST_Intersection`; neighbourhood lengths should not be summed to estimate a citywide network total.
5. **Sparse traffic-volume sampling**: The midblock vehicle count file (`17,568` observations across `27` roads and `40` sessions) spans April 2021 – August 18, 2022 and serves only as contextual coverage (`J2`), not a 2022–2025 exposure denominator.

---

## Repository Structure

```text
├── .github/workflows/ci.yml      # Unit tests, export validation, secret scan & live PostGIS 16 CI
├── data/
│   ├── manifest.json             # Authoritative SHA-256 manifest & Open Data Toronto/TPS URLs
│   └── processed/                # Validated CSV (6), JSON (5), and optimized 206 KB GeoJSON (1)
├── docs/                         # Architecture, ERD, Data Dictionary, Performance, Security, Career & Next.js Guide
├── sql/                          # Modular 7-stage PostgreSQL/PostGIS SQL pipeline (01–07)
├── src/toronto_road_safety/      # Python ETL orchestrator, GeoJSON optimizer, QA validator & CLI
├── tests/                        # Data integrity, GeoJSON, SQL audit, security & live PostGIS tests
├── docker-compose.yml            # Local PostGIS 16 + Python/GDAL pipeline stack
├── Dockerfile                    # Reproducible ETL runtime
└── Makefile                      # Single-command workflow targets
```

---

## Attribution, Licensing & Project History

- **Origin**: Adapted and substantially re-engineered from a completed University of Toronto **GGR381 Spatial Databases** group project (original academic submission preserved separately as a local backup).
- **Independent Portfolio Engineering**: All repository architecture, modular 7-stage SQL refactoring, schema normalization, indexing fixes, Python ETL & CLI, Docker/CI automation, automated QA & security test suites, SVG diagrams, and lightweight Next.js JSON/GeoJSON export pipelines were independently designed and implemented by **Brad Ramnarinesingh**.
- **Data Licence**: Contains information licensed under the [Open Government Licence – Toronto](https://open.toronto.ca/open-data-license/), Toronto Police Service Public Safety Data Portal, and [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/reference/licence).
- **Code Licence**: MIT License (see [LICENSE](LICENSE)).

See [docs/portfolio_integration.md](docs/portfolio_integration.md) for Next.js integration instructions and [docs/career_materials.md](docs/career_materials.md) for résumé and LinkedIn summaries.

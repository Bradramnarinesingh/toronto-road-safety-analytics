# System Architecture & Technical Decisions

![Toronto Road Safety Analytics Architecture](assets/architecture_diagram.svg)

## End-to-End Pipeline Flow

```mermaid
flowchart LR
    A[7 Open Data Sources\n4 Shapefiles + 3 CSVs] -->|SHA-256 Manifest Gate| B[Python + GDAL ETL\nogr2ogr & COPY]
    B --> C[(raw.* Schema\nStaging Tables)]
    C -->|Stage 03 SQL\nEPSG:26917 + Validation| D[(core.* Schema\n8 Normalized Tables\n6 GiST + 7 B-tree Indexes)]
    D --> E[analytics.* Views\nTemporal, Spatial & Normalized Ranks]
    D --> F[qa.* Validation Suite\n13 Automated Assertions]
    D --> G[EXPLAIN ANALYZE\nGiST vs Seq-Scan Benchmarks]
    E --> H[Processed Exports\n6 CSVs · 5 JSONs · 206 KB GeoJSON]
    H --> I[Next.js Portfolio\nInteractive Map & Charts]
    H --> J[QGIS / BI Tools]
```

## Modular SQL Pipeline Stages

| Stage | Directory | Responsibility |
| --- | --- | --- |
| 01 | `sql/01_schema/` | Idempotent PostGIS extension, `raw`/`core`/`analytics`/`qa` schemas, explicit geometry subtypes, lookup tables, `CHECK` constraints, and stored generated columns. |
| 02 | `sql/02_staging/` | Raw staging DDL for CSV sources (`pedestrian_network`, `traffic_volume`, `profiles_wide`). |
| 03 | `sql/03_core/` | Deterministic transformations into `core.*` in `EPSG:26917`, including immediate `core.neighbourhoods` GiST indexing before signal spatial joins, census unpivoting, and full GiST + B-tree index creation + `ANALYZE`. |
| 04 | `sql/04_analytics/` | Reusable analytical views (`v_injury_fatal_collisions`, `v_annual_summary`, `v_neighbourhood_metrics`, `v_top10_vs_rest`) and standalone query scripts (`A1`–`A2`, `S1`–`S4`, `J1`–`J2`, `Q1`–`Q5`, plus monthly/day-of-week seasonality). |
| 05 | `sql/05_validation/` | Automated SQL assertion suite persisted to `qa.validation_results`; raises an exception on any `CRITICAL` failure so CI/CD fails loudly. |
| 06 | `sql/06_performance/` | Live `EXPLAIN (ANALYZE, BUFFERS)` benchmarks comparing indexed execution plans against sequential-scan baselines. |
| 07 | `sql/07_exports/` | Web-ready WGS84 (`EPSG:4326`) GeoJSON export view using `ST_SimplifyPreserveTopology` and 5-decimal precision rounding. |

## Architectural Decision Records (ADRs)

### ADR-001: Metric Projection (`EPSG:26917`) for Analysis, `EPSG:4326` for Web Delivery
- **Decision**: Reproject all five spatial layers into NAD83 / UTM zone 17N (`EPSG:26917`) inside `core.*`, and transform back to WGS84 (`EPSG:4326`) exclusively at export time.
- **Rationale**: `EPSG:26917` yields true metre-based lengths (`ST_Length`) and proximity predicates (`ST_DWithin(..., 25.0)`) across Toronto without spherical distortion, while RFC 7946 GeoJSON requires `EPSG:4326` for web mapping libraries.

### ADR-002: Retaining All 6,020 Pedestrian Events in `core.traffic_collisions`
- **Problem**: In the original academic script, `core.traffic_collisions` pre-filtered out non-injury/non-fatal collisions (leaving 4,416 rows), forcing Query `Q2` (fatal share of *all* 6,020 reported pedestrian collisions) to query `raw.traffic_collisions` directly and repeat trimming/deduplication logic.
- **Decision**: Store all 6,020 deduplicated 2022–2025 pedestrian-involved collisions in `core.traffic_collisions` with `is_injury`, `fatalities`, and `STORED` generated columns (`is_fatal`, `is_injury_or_fatal`), exposing the 4,416 injury-or-fatal analytical subset through `analytics.v_injury_fatal_collisions`.
- **Outcome**: Zero `raw.*` references anywhere in `sql/04_analytics/`, enforced automatically by `tests/test_sql_pipeline.py`.

### ADR-003: Published `HOOD_158` Join Over Point-in-Polygon Assignment
- **Decision**: Join collisions to neighbourhoods using Toronto Police Service's published `HOOD_158` attribute rather than `ST_Covers(n.geom, c.geom)`, while auditing point-to-polygon agreement via Query `S1`.
- **Rationale**: TPS privacy documentation states that public coordinates are offset toward the nearest intersection. Query `S1` confirmed that 669 of 4,174 linked events (16.03%) fall outside their coded neighbourhood polygon after offsetting. Point-in-polygon assignment would misattribute boundary-adjacent collisions.

### ADR-004: Explicit Unresolved Location Class (Intersection vs. Midblock)
- **Decision**: Refuse to fabricate an intersection-vs-midblock crash classification by buffering offset collision points against centreline endpoints or traffic signals.
- **Rationale**: Buffering intersection-offset coordinates measures TPS's geocoding offset rather than true crash location, and `traffic_signals.midblock_route` describes signal placement rather than crash events.

### ADR-005: Pre-ETL GiST Index Creation & B-tree Foreign-Key Coverage
- **Problem**: The original script created all five GiST indexes *after* populating `core.traffic_signals` via a lateral `ST_Covers` join against `core.neighbourhoods`, forcing an unindexed scan during ETL, and created zero B-tree indexes on foreign keys or filter columns.
- **Decision**: Create `idx_neighbourhoods_geom` immediately after loading `core.neighbourhoods` (Stage 03.01), and add 7 targeted B-tree/partial indexes on foreign keys, `collision_year`, `feature_code`, and `(road_id, time_start)`.

### ADR-006: Lightweight Web GeoJSON Optimization
- **Decision**: Simplify polygon rings with topology-preserving Douglas-Peucker simplification and round coordinates to 5 decimal places (~1.1 m precision), stripping whitespace and embedding all 158 neighbourhoods' normalized metrics.
- **Outcome**: Reduced GeoJSON payload from **1,474,161 bytes (46,564 vertices)** to **210,908 bytes (5,045 vertices)** — an **85.7% payload reduction** while tripling attribute richness for the Next.js frontend.

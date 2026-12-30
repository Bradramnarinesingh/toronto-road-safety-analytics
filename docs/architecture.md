# System Architecture & Technical Decisions

![Toronto Road Safety Analytics Architecture](assets/architecture_diagram.svg)

## End-to-End Pipeline Flow

```mermaid
flowchart LR
    A[7 Open Data Sources\n1.01M Source Records] -->|SHA-256 Manifest Gate| B[Python + GDAL ETL\nogr2ogr & COPY]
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
| 03 | `sql/03_core/` | Deterministic transformations into `core.*` in `EPSG:26917`, including immediate `core.neighbourhoods` GiST indexing prior to signal spatial joins, 2021 Census unpivoting, and full GiST + B-tree index creation + `ANALYZE`. |
| 04 | `sql/04_analytics/` | Reusable analytical views (`v_injury_fatal_collisions`, `v_annual_summary`, `v_neighbourhood_metrics`, `v_top10_vs_rest`) and query scripts (`A1`–`A2`, `S1`–`S4`, `J1`–`J2`, `Q1`–`Q5`, plus monthly, day-of-week, and hourly seasonality). |
| 05 | `sql/05_validation/` | Automated SQL assertion suite persisted in `qa.validation_results`; raises an exception on any `CRITICAL` failure so CI pipelines fail immediately. |
| 06 | `sql/06_performance/` | Live `EXPLAIN (ANALYZE, BUFFERS)` benchmarks comparing indexed execution plans against sequential-scan baselines. |
| 07 | `sql/07_exports/` | Web-ready WGS84 (`EPSG:4326`) GeoJSON export view using `ST_SimplifyPreserveTopology` and 5-decimal coordinate precision rounding. |

## Architectural Decision Records (ADRs)

### ADR-001: Metric Projection (`EPSG:26917`) for Analysis, `EPSG:4326` for Web Delivery
- **Decision**: Reproject all five spatial layers into NAD83 / UTM zone 17N (`EPSG:26917`) inside `core.*`, and transform back to WGS84 (`EPSG:4326`) strictly at export time.
- **Rationale**: `EPSG:26917` yields true metre-based lengths (`ST_Length`) and proximity predicates (`ST_DWithin(..., 25.0)`) across Toronto without spherical distortion, while RFC 7946 GeoJSON requires `EPSG:4326` for web mapping clients.

### ADR-002: Complete Pedestrian Event Scope in `core.traffic_collisions`
- **Context**: Analytical reporting requires both the **6,020** all-severity pedestrian-involved events (for `Q2` fatal share of all reported pedestrian collisions) and the **4,416** injury-or-fatal subset (for `A1`, `Q1`, `Q3`, `Q4`, and `Q5`).
- **Decision**: Store all 6,020 deduplicated 2022–2025 pedestrian-involved collisions in `core.traffic_collisions` with `is_injury`, `fatalities`, and `STORED` generated columns (`is_fatal`, `is_injury_or_fatal`), exposing the 4,416 injury-or-fatal subset through `analytics.v_injury_fatal_collisions`.
- **Outcome**: Clean separation between staging and analytics with zero `raw.*` references anywhere in `sql/04_analytics/`, enforced by `tests/test_sql_pipeline.py`.

### ADR-003: Published `HOOD_158` Join Over Point-in-Polygon Assignment
- **Decision**: Join collisions to neighbourhoods using Toronto Police Service's published `HOOD_158` attribute rather than `ST_Covers(n.geom, c.geom)`, while auditing point-to-polygon agreement via Query `S1`.
- **Rationale**: TPS privacy documentation specifies that public coordinates are offset toward the nearest intersection. Query `S1` confirmed that 669 of 4,174 linked events (16.03%) fall outside their coded neighbourhood polygon after offsetting; spatial point-in-polygon assignment would misattribute boundary-adjacent collisions.

### ADR-004: Explicit Unresolved Intersection vs. Midblock Classification
- **Decision**: Avoid fabricating an intersection-versus-midblock crash classification by buffering offset collision points against centreline endpoints or traffic signals.
- **Rationale**: Buffering intersection-offset coordinates measures TPS's geocoding offset rather than true crash location, and `traffic_signals.midblock_route` describes signal infrastructure placement rather than collision events.

### ADR-005: Pre-ETL GiST Indexing & Targeted B-Tree Foreign-Key Coverage
- **Decision**: Create `idx_neighbourhoods_geom` (GiST) and run `ANALYZE` immediately after loading `core.neighbourhoods` in Stage 03.01, and maintain 7 B-tree/partial indexes on foreign keys, `collision_year`, `feature_code`, and `(road_id, time_start)`.
- **Rationale**: Ensures PostgreSQL uses R-tree bounding-box pruning during Stage 03.02 `ST_Covers` signal assignment (`2,563` signals against `158` polygons) and eliminates sequential scans during neighbourhood joins and temporal filtering.

### ADR-006: Lightweight Web GeoJSON Optimization
- **Decision**: Simplify polygon rings using Douglas-Peucker simplification with closed-ring protection, round coordinates to 5 decimal places (~1.1 m precision), strip redundant whitespace, and embed all 20 neighbourhood metrics per feature.
- **Outcome**: Reduced GeoJSON payload from **1,474,161 bytes (46,564 vertices)** to **210,908 bytes (5,045 vertices)** — an **85.7% payload reduction** suitable for direct client rendering in Next.js.

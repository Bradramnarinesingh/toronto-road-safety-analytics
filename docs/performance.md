# Query Performance & Indexing Strategy

## Indexing Architecture

The refactored schema adds **7 relational B-tree/partial indexes** alongside **6 GiST spatial indexes** and resolves an ETL index-ordering bottleneck present in the original academic build.

### 1. Spatial Indexes (GiST — `EPSG:26917`)

| Index Name | Table | Filter / Predicate Supported |
| --- | --- | --- |
| `idx_neighbourhoods_geom` | `core.neighbourhoods` | Built **immediately** in Stage 03.01 to accelerate Stage 03.02 signal `ST_Covers` assignment as well as `S2`, `S3`, and `Q4`. |
| `idx_centreline_geom` | `core.centreline` | Accelerates `ST_Intersects(n.geom, r.geom)` bounding-box filtering across 64,382 linear features (`S2`, `Q4`). |
| `idx_traffic_collisions_geom` | `core.traffic_collisions` (partial `WHERE geom IS NOT NULL`) | Supports map-extent queries and `ST_Covers` QA (`S1`) while skipping 242 null-geometry `NSA` rows. |
| `idx_traffic_signals_geom` | `core.traffic_signals` | Accelerates `ST_Within(s.geom, n.geom)` interior signal counts (`S3`) and `ST_DWithin` checks (`S4`). |
| `idx_pedestrian_network_geom` | `core.pedestrian_network` | Accelerates `ST_Intersects` pedestrian-network clipping across 87,105 MultiLineStrings (`Q4`) and `ST_DWithin(..., 25.0)` (`S4`). |
| `idx_traffic_volume_geom` | `core.traffic_volume` (partial `WHERE geom IS NOT NULL`) | Supports `Q5` count-session `ST_Covers` polygon assignment without querying `raw.*`. |

### 2. Relational Indexes (B-tree — Newly Added)

| Index Name | Table & Columns | Analytical Workload Accelerated |
| --- | --- | --- |
| `idx_centreline_centreline_id` | `core.centreline (centreline_id)` | Built before Stage 03.02 `traffic_volume` join to avoid full scan of 64,382 roads. |
| `idx_centreline_feature_code` | `core.centreline (feature_code)` | Accelerates vehicular road filtering (`Q4` join to `core.road_feature_classes`). |
| `idx_traffic_collisions_neighbourhood_id` | `core.traffic_collisions (neighbourhood_id)` | Eliminates sequential scan during `J1` / `Q3` neighbourhood joins and FK enforcement. |
| `idx_traffic_collisions_year_severity` | `core.traffic_collisions (collision_year, is_injury, is_fatal) WHERE is_injury_or_fatal` | Partial covering index for `A1`, `Q1`, and `v_injury_fatal_collisions` aggregations. |
| `idx_traffic_signals_neighbourhood_id` | `core.traffic_signals (neighbourhood_id)` | Foreign-key lookup & neighbourhood filtering. |
| `idx_pedestrian_network_signal_record_id` | `core.pedestrian_network (signal_record_id) WHERE signal_record_id IS NOT NULL` | Partial index covering only the 3,617 PX-linked rows out of 87,105 (95.8% smaller than a full index!), directly accelerating `S4`. |
| `idx_traffic_volume_road_time` | `core.traffic_volume (road_id, time_start)` | Accelerates `J2` min/max timestamp aggregation and `Q5` typed date-range filtering. |
| `idx_traffic_volume_count_id` | `core.traffic_volume (count_id)` | Accelerates session-level grouping in `Q5`. |

## ETL Index-Ordering Bugfix

In the original academic `GGR381_Analysis.sql`, `neighbourhoods_geom_idx` was created **after** `CREATE TABLE traffic_signals AS ... LEFT JOIN LATERAL (... ST_Covers(n.geom, g.geom))`. Because PostgreSQL had no spatial index on `neighbourhoods.geom` during signal loading, it had to evaluate up to `2,563 × 158 = 404,954` point-in-polygon checks sequentially. Moving `CREATE INDEX idx_neighbourhoods_geom` + `ANALYZE core.neighbourhoods` to Stage 03.01 allows the planner to use R-tree bounding-box pruning during signal assignment.

## Running Live `EXPLAIN (ANALYZE, BUFFERS)` Benchmarks

This repository includes an executable SQL and Python benchmark suite comparing indexed execution plans (`enable_indexscan = on, enable_bitmapscan = on`) against sequential-scan baselines (`enable_indexscan = off, enable_bitmapscan = off`) across `S2`, `S3`, `S4`, and `J1`:

```bash
# Via psql against local Docker PostGIS
psql "$DATABASE_URL" -f sql/06_performance/01_explain_analyze.sql

# Or structured JSON output via Python CLI
make benchmark
```

> **Verification Transparency**: On the local development workstation used during repository refactoring (Windows without Docker Desktop or a local PostgreSQL server installed), live `EXPLAIN ANALYZE` execution times were **not** fabricated or estimated. Live PostGIS execution and index verification run automatically via `docker compose --profile etl` and in GitHub Actions CI (`postgis/postgis:16-3.4`). Prior full-dataset rebuild verification of the five GiST indexes and all query results was completed on PostgreSQL 18.7 / PostGIS 3.6.3 / GDAL 3.8.5 (recorded in the archived academic audit).

# Query Performance & Indexing Strategy

## Indexing Architecture

The `core` schema pairs **6 GiST spatial indexes** with **7 targeted B-tree and partial relational indexes** to support both ETL spatial assignment and analytical query workloads across more than one million source records.

### 1. Spatial Indexes (GiST — `EPSG:26917`)

| Index Name | Table | Workload Supported |
| --- | --- | --- |
| `idx_neighbourhoods_geom` | `core.neighbourhoods` | Built **immediately** in Stage 03.01 (followed by `ANALYZE`) to accelerate Stage 03.02 `ST_Covers` signal assignment, plus `S2`, `S3`, and `Q4`. |
| `idx_centreline_geom` | `core.centreline` | Accelerates `ST_Intersects(n.geom, r.geom)` bounding-box pruning across 64,382 linear features (`S2`, `Q4`). |
| `idx_traffic_collisions_geom` | `core.traffic_collisions` (`WHERE geom IS NOT NULL`) | Supports map-extent queries and `ST_Covers` QA (`S1`) while skipping 242 null-geometry `NSA` records. |
| `idx_traffic_signals_geom` | `core.traffic_signals` | Accelerates `ST_Within(s.geom, n.geom)` interior signal counts (`S3`) and `ST_DWithin` proximity checks (`S4`). |
| `idx_pedestrian_network_geom` | `core.pedestrian_network` | Accelerates `ST_Intersects` pedestrian-network clipping across 87,105 MultiLineStrings (`Q4`) and `ST_DWithin(..., 25.0)` (`S4`). |
| `idx_traffic_volume_geom` | `core.traffic_volume` (`WHERE geom IS NOT NULL`) | Supports `Q5` count-session `ST_Covers` polygon assignment directly from `core.traffic_volume`. |

### 2. Relational & Partial Indexes (B-tree)

| Index Name | Table & Columns | Workload Supported |
| --- | --- | --- |
| `idx_centreline_centreline_id` | `core.centreline (centreline_id)` | Built prior to Stage 03.02 `traffic_volume` loading to avoid sequential scans across 64,382 road segments. |
| `idx_centreline_feature_code` | `core.centreline (feature_code)` | Accelerates vehicular road filtering (`Q4` join to `core.road_feature_classes`). |
| `idx_traffic_collisions_neighbourhood_id` | `core.traffic_collisions (neighbourhood_id)` | Accelerates `J1` / `Q3` neighbourhood aggregations and foreign-key lookups. |
| `idx_traffic_collisions_year_severity` | `core.traffic_collisions (collision_year, is_injury, is_fatal) WHERE is_injury_or_fatal` | Partial index targeting the 4,416 injury-or-fatal analytical subset for `A1`, `Q1`, and `v_injury_fatal_collisions`. |
| `idx_traffic_signals_neighbourhood_id` | `core.traffic_signals (neighbourhood_id)` | Foreign-key lookup and neighbourhood filtering. |
| `idx_pedestrian_network_signal_record_id` | `core.pedestrian_network (signal_record_id) WHERE signal_record_id IS NOT NULL` | Partial index covering only the 3,617 PX-linked records out of 87,105 (**95.8% smaller** than a full-table index), directly accelerating `S4`. |
| `idx_traffic_volume_road_time` | `core.traffic_volume (road_id, time_start)` | Accelerates `J2` timestamp range aggregations and `Q5` typed interval filtering. |
| `idx_traffic_volume_count_id` | `core.traffic_volume (count_id)` | Accelerates session-level grouping in `Q5`. |

## Pre-ETL Spatial Index Ordering

During Stage 03.02, each of the 2,563 traffic signals is matched to a neighbourhood polygon using a lateral `ST_Covers(n.geom, projected.geom)` lookup. Creating `idx_neighbourhoods_geom` and running `ANALYZE core.neighbourhoods` in Stage 03.01 ensures PostgreSQL leverages R-tree bounding-box filtering rather than evaluating up to `2,563 × 158 = 404,954` unindexed point-in-polygon tests.

## Running Live `EXPLAIN (ANALYZE, BUFFERS)` Benchmarks

The repository includes both SQL and Python harnesses to measure live execution time and shared buffer hits with indexes enabled (`enable_indexscan = on, enable_bitmapscan = on`) versus sequential-scan baselines (`enable_indexscan = off, enable_bitmapscan = off`) across `S2`, `S3`, `S4`, and `J1`:

```bash
# Run SQL benchmark report against a live PostgreSQL/PostGIS instance
psql "$DATABASE_URL" -f sql/06_performance/01_explain_analyze.sql

# Or emit structured JSON metrics via Docker / Python CLI
make benchmark
```

Execution timings are intentionally omitted from static documentation so only hardware-verified measurements from a live PostgreSQL/PostGIS run are reported.

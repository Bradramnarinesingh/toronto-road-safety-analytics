-- =============================================================================
-- Stage 06.01: Query Performance Analysis (EXPLAIN ANALYZE + BUFFERS)
-- =============================================================================
-- Benchmarks spatial joins and analytical aggregations WITH GiST/B-tree
-- indexes enabled versus sequential-scan baselines (enable_indexscan = off,
-- enable_bitmapscan = off) on the live PostgreSQL/PostGIS database.
--
-- Usage:
--   psql "$DATABASE_URL" -f sql/06_performance/01_explain_analyze.sql
-- =============================================================================

\echo '=== Benchmark 1A: S2 Road-Neighbourhood Intersection (WITH GiST Index) ==='
SET enable_indexscan = on;
SET enable_bitmapscan = on;
EXPLAIN (ANALYZE, BUFFERS)
SELECT n.neighbourhood_id,
       SUM(ST_Length(ST_Intersection(n.geom, r.geom))) / 1000.0 AS road_km
FROM core.neighbourhoods AS n
INNER JOIN core.centreline AS r
    ON ST_Intersects(n.geom, r.geom)
INNER JOIN core.road_feature_classes AS fc
    ON fc.feature_code = r.feature_code
WHERE fc.is_vehicular_road
GROUP BY n.neighbourhood_id;

\echo '=== Benchmark 1B: S2 Road-Neighbourhood Intersection (NO Index Baseline) ==='
SET enable_indexscan = off;
SET enable_bitmapscan = off;
EXPLAIN (ANALYZE, BUFFERS)
SELECT n.neighbourhood_id,
       SUM(ST_Length(ST_Intersection(n.geom, r.geom))) / 1000.0 AS road_km
FROM core.neighbourhoods AS n
INNER JOIN core.centreline AS r
    ON ST_Intersects(n.geom, r.geom)
INNER JOIN core.road_feature_classes AS fc
    ON fc.feature_code = r.feature_code
WHERE fc.is_vehicular_road
GROUP BY n.neighbourhood_id;

\echo '=== Benchmark 2A: S3 Interior Signal Count via ST_Within (WITH GiST Index) ==='
SET enable_indexscan = on;
SET enable_bitmapscan = on;
EXPLAIN (ANALYZE, BUFFERS)
SELECT n.neighbourhood_id, COUNT(s.signal_record_id) AS signals_interior
FROM core.neighbourhoods AS n
LEFT JOIN core.traffic_signals AS s
    ON ST_Within(s.geom, n.geom)
GROUP BY n.neighbourhood_id;

\echo '=== Benchmark 2B: S3 Interior Signal Count via ST_Within (NO Index Baseline) ==='
SET enable_indexscan = off;
SET enable_bitmapscan = off;
EXPLAIN (ANALYZE, BUFFERS)
SELECT n.neighbourhood_id, COUNT(s.signal_record_id) AS signals_interior
FROM core.neighbourhoods AS n
LEFT JOIN core.traffic_signals AS s
    ON ST_Within(s.geom, n.geom)
GROUP BY n.neighbourhood_id;

\echo '=== Benchmark 3A: S4 Pedestrian-Signal 25m Proximity QA (WITH B-tree + GiST) ==='
SET enable_indexscan = on;
SET enable_bitmapscan = on;
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*) FILTER (WHERE ST_DWithin(p.geom, s.geom, 25.0)) AS within_25_m,
       COUNT(*) FILTER (WHERE NOT ST_DWithin(p.geom, s.geom, 25.0)) AS beyond_25_m
FROM core.pedestrian_network AS p
INNER JOIN core.traffic_signals AS s
    USING (signal_record_id);

\echo '=== Benchmark 4: J1 Neighbourhood Collision Aggregation (WITH B-tree FK Index) ==='
SET enable_indexscan = on;
SET enable_bitmapscan = on;
EXPLAIN (ANALYZE, BUFFERS)
SELECT n.neighbourhood_id,
       n.neighbourhood_name,
       p.population,
       COUNT(c.event_id) AS injury_or_fatal_events,
       COUNT(c.event_id) FILTER (WHERE c.is_injury) AS injury_events,
       COUNT(c.event_id) FILTER (WHERE c.is_fatal) AS fatal_events
FROM core.neighbourhoods AS n
LEFT JOIN core.neighbourhood_profiles AS p USING (neighbourhood_id)
LEFT JOIN analytics.v_injury_fatal_collisions AS c USING (neighbourhood_id)
GROUP BY n.neighbourhood_id, n.neighbourhood_name, p.population
ORDER BY injury_events DESC, n.neighbourhood_id;

-- Restore planner defaults
RESET enable_indexscan;
RESET enable_bitmapscan;

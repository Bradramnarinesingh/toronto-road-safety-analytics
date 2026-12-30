-- =============================================================================
-- Stage 04.03: Spatial Relationship & Data Quality Queries (S1–S4)
-- =============================================================================

-- S1: Audit spatial agreement between published neighbourhood code (HOOD_158)
--     and privacy-offset collision point coordinates using ST_Covers.
SELECT
    CASE
        WHEN n.neighbourhood_id IS NULL        THEN 'No linked neighbourhood'
        WHEN c.geom IS NULL OR n.geom IS NULL  THEN 'Missing geometry'
        WHEN ST_Covers(n.geom, c.geom)         THEN 'Published point covered'
        ELSE 'Published point outside linked polygon'
    END      AS status,
    COUNT(*) AS events
FROM analytics.v_injury_fatal_collisions AS c
LEFT JOIN core.neighbourhoods AS n
    USING (neighbourhood_id)
GROUP BY status
ORDER BY status;

-- S2: Total clipped centreline length per neighbourhood (all TCL classes).
--     Shared-boundary segments may contribute to adjacent neighbourhoods;
--     do not sum across rows to estimate total citywide road length.
SELECT
    n.neighbourhood_id,
    n.neighbourhood_name,
    ROUND(SUM(ST_Length(ST_Intersection(n.geom, r.geom)))::numeric, 3) AS intersecting_network_m
FROM core.neighbourhoods AS n
INNER JOIN core.centreline AS r
    ON ST_Intersects(n.geom, r.geom)
GROUP BY n.neighbourhood_id, n.neighbourhood_name
ORDER BY n.neighbourhood_id;

-- S3: Traffic signals strictly inside each neighbourhood (excludes shared boundaries).
SELECT
    n.neighbourhood_id,
    n.neighbourhood_name,
    COUNT(s.signal_record_id) AS signals_interior
FROM core.neighbourhoods AS n
LEFT JOIN core.traffic_signals AS s
    ON ST_Within(s.geom, n.geom)
GROUP BY n.neighbourhood_id, n.neighbourhood_name
ORDER BY n.neighbourhood_id;

-- S4: Spatial QA of PX-linked pedestrian network features within 25 m of
--     their referenced traffic signal (EPSG:26917 metric distance).
SELECT
    COUNT(*)                                                   AS linked_features,
    COUNT(*) FILTER (WHERE p.geom IS NULL OR s.geom IS NULL)   AS missing_geometry,
    COUNT(*) FILTER (WHERE ST_DWithin(p.geom, s.geom, 25.0))   AS within_25_m,
    COUNT(*) FILTER (WHERE NOT ST_DWithin(p.geom, s.geom, 25.0)) AS beyond_25_m
FROM core.pedestrian_network AS p
INNER JOIN core.traffic_signals AS s
    USING (signal_record_id);

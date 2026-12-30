-- =============================================================================
-- Stage 03.02: Load Centreline, Traffic Signals, Pedestrian Network & Traffic Volume
-- =============================================================================

BEGIN;

TRUNCATE TABLE
    core.traffic_volume,
    core.pedestrian_network,
    core.traffic_signals,
    core.centreline
RESTART IDENTITY CASCADE;

-- 1. Centreline road and linear network
INSERT INTO core.centreline (
    road_id,
    centreline_id,
    linear_name_full,
    linear_name_full_legal,
    feature_code,
    feature_description,
    from_intersection_id,
    to_intersection_id,
    geom
)
SELECT
    r.ogc_fid                          AS road_id,
    r.centrel2::bigint                 AS centreline_id,
    NULLIF(TRIM(r.linear_4), '')       AS linear_name_full,
    NULLIF(TRIM(r.linear_5), '')       AS linear_name_full_legal,
    r.feature35::integer               AS feature_code,
    NULLIF(TRIM(r.feature36), '')      AS feature_description,
    r.from_in31::bigint                AS from_intersection_id,
    r.to_inte32::bigint                AS to_intersection_id,
    ST_Multi(ST_Transform(r.geom, 26917))::geometry(MultiLineString, 26917) AS geom
FROM raw.centreline AS r;

-- Index centreline_id prior to joining traffic_volume
CREATE INDEX IF NOT EXISTS idx_centreline_centreline_id
    ON core.centreline (centreline_id);

-- 2. Traffic signals (uses pre-built idx_neighbourhoods_geom GiST index)
-- Assign neighbourhood_id only when strictly one polygon covers the signal.
INSERT INTO core.traffic_signals (
    signal_record_id,
    signal_id,
    main_street,
    side_street_1,
    side_street_2,
    midblock_route,
    node_id,
    neighbourhood_id,
    geom
)
SELECT
    s.ogc_fid                     AS signal_record_id,
    NULLIF(TRIM(s.px2), '')       AS signal_id,
    NULLIF(TRIM(s.main_st3), '')  AS main_street,
    NULLIF(TRIM(s.side1_s5), '')  AS side_street_1,
    NULLIF(TRIM(s.side2_s6), '')  AS side_street_2,
    NULLIF(TRIM(s.midbloc4), '')  AS midblock_route,
    s.node_id18::bigint           AS node_id,
    matched.neighbourhood_id,
    projected.geom
FROM raw.traffic_signals AS s
CROSS JOIN LATERAL (
    SELECT ST_GeometryN(ST_Transform(s.geom, 26917), 1)::geometry(Point, 26917) AS geom
) AS projected
LEFT JOIN LATERAL (
    SELECT MIN(n.neighbourhood_id) AS neighbourhood_id
    FROM core.neighbourhoods AS n
    WHERE ST_Covers(n.geom, projected.geom)
    HAVING COUNT(*) = 1
) AS matched ON TRUE;

-- 3. Pedestrian network (parse embedded WGS84 GeoJSON -> EPSG:26917 MultiLineString)
-- Link PX code only when it uniquely identifies a single traffic signal record.
WITH unique_signals AS (
    SELECT
        TRIM(signal_id)       AS px,
        MIN(signal_record_id) AS signal_record_id
    FROM core.traffic_signals
    WHERE NULLIF(TRIM(signal_id), '') IS NOT NULL
    GROUP BY TRIM(signal_id)
    HAVING COUNT(*) = 1
)
INSERT INTO core.pedestrian_network (
    pedestrian_feature_id,
    source_object_id,
    road_type,
    sidewalk_description,
    crosswalk,
    crosswalk_type,
    signal_id,
    px_type,
    signal_record_id,
    geom
)
SELECT
    p.source_row_id                        AS pedestrian_feature_id,
    NULLIF(TRIM(p.objectid), '')           AS source_object_id,
    NULLIF(TRIM(p.road_type), '')          AS road_type,
    NULLIF(TRIM(p.sidewalk_description), '') AS sidewalk_description,
    NULLIF(TRIM(p.crosswalk), '')          AS crosswalk,
    NULLIF(TRIM(p.crosswalk_type), '')     AS crosswalk_type,
    NULLIF(TRIM(p.px), '')                 AS signal_id,
    NULLIF(TRIM(p.px_type), '')            AS px_type,
    u.signal_record_id,
    ST_Multi(
        ST_Transform(
            ST_SetSRID(ST_GeomFromGeoJSON(NULLIF(TRIM(p.geometry), '')), 4326),
            26917
        )
    )::geometry(MultiLineString, 26917)    AS geom
FROM raw.pedestrian_network AS p
LEFT JOIN unique_signals AS u
    ON TRIM(p.px) = u.px;

-- 4. Midblock traffic volume observations (typed TIMESTAMP + validated Point geom)
-- Link to centreline only when centreline_id uniquely identifies one road segment.
WITH unique_roads AS (
    SELECT
        centreline_id,
        MIN(road_id) AS road_id
    FROM core.centreline
    GROUP BY centreline_id
    HAVING COUNT(*) = 1
)
INSERT INTO core.traffic_volume (
    observation_id,
    source_id,
    count_id,
    location_name,
    centreline_id,
    road_id,
    time_start,
    time_end,
    direction,
    volume_15min,
    longitude,
    latitude,
    geom
)
SELECT
    v.source_row_id                                      AS observation_id,
    NULLIF(TRIM(v.id), '')                               AS source_id,
    TRIM(v.count_id)                                     AS count_id,
    NULLIF(TRIM(v.location_name), '')                    AS location_name,
    NULLIF(TRIM(v.centreline_id), '')::bigint            AS centreline_id,
    r.road_id,
    TRIM(v.time_start)::timestamp WITHOUT TIME ZONE      AS time_start,
    TRIM(v.time_end)::timestamp WITHOUT TIME ZONE        AS time_end,
    NULLIF(TRIM(v.direction), '')                        AS direction,
    NULLIF(TRIM(v.volume_15min), '')::numeric::integer   AS volume_15min,
    NULLIF(TRIM(v.longitude), '')::double precision      AS longitude,
    NULLIF(TRIM(v.latitude), '')::double precision       AS latitude,
    CASE
        WHEN NULLIF(TRIM(v.longitude), '')::double precision BETWEEN -80.0 AND -79.0
         AND NULLIF(TRIM(v.latitude), '')::double precision  BETWEEN  43.0 AND  44.0
        THEN ST_Transform(
                 ST_SetSRID(
                     ST_MakePoint(
                         TRIM(v.longitude)::double precision,
                         TRIM(v.latitude)::double precision
                     ),
                     4326
                 ),
                 26917
             )::geometry(Point, 26917)
        ELSE NULL
    END AS geom
FROM raw.traffic_volume AS v
LEFT JOIN unique_roads AS r
    ON r.centreline_id = NULLIF(TRIM(v.centreline_id), '')::bigint;

COMMIT;

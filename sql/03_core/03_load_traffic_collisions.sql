-- =============================================================================
-- Stage 03.03: Load Deduplicated Pedestrian-Involved Collisions (2022–2025)
-- =============================================================================
-- Retains all 6,020 deduplicated 2022–2025 pedestrian-involved collision events
-- across all severities so that both Q2 (fatal share of all 6,020 pedestrian
-- collisions) and A1/Q1/Q3/Q4/Q5 (the 4,416 injury-or-fatal subset) query the
-- clean core schema exclusively.
--
-- Privacy-offset note:
--   TPS shifts public coordinates to nearby intersections. Neighbourhood
--   assignment uses the published HOOD_158 code; coordinates within the
--   Toronto bounding box (-80..-79, 43..44) are retained solely for S1 QA checks.
-- =============================================================================

BEGIN;

TRUNCATE TABLE core.traffic_collisions RESTART IDENTITY CASCADE;

INSERT INTO core.traffic_collisions (
    event_id,
    collision_date,
    collision_year,
    collision_month,
    day_of_week,
    collision_hour,
    is_pedestrian,
    is_injury,
    fatalities,
    source_neighbourhood_id,
    neighbourhood_id,
    longitude,
    latitude,
    geom
)
SELECT DISTINCT ON (TRIM(c.event_uniq))
    TRIM(c.event_uniq)::varchar(17)                            AS event_id,
    c.occ_date::date                                           AS collision_date,
    EXTRACT(YEAR FROM c.occ_date)::smallint                    AS collision_year,
    EXTRACT(MONTH FROM c.occ_date)::smallint                   AS collision_month,
    NULLIF(TRIM(c.occ_dow), '')                                AS day_of_week,
    CASE
        WHEN TRIM(c.occ_hour) ~ '^[0-9]+$'
         AND TRIM(c.occ_hour)::integer BETWEEN 0 AND 23
        THEN TRIM(c.occ_hour)::smallint
        ELSE NULL
    END                                                        AS collision_hour,
    TRUE                                                       AS is_pedestrian,
    (UPPER(TRIM(c.injury_col)) = 'YES')                        AS is_injury,
    COALESCE(c.fatalities::integer, 0)                         AS fatalities,
    NULLIF(TRIM(c.hood_158), '')                               AS source_neighbourhood_id,
    n.neighbourhood_id                                         AS neighbourhood_id,
    c.long_wgs84::numeric(18, 11)                              AS longitude,
    c.lat_wgs84::numeric(18, 11)                               AS latitude,
    CASE
        WHEN c.long_wgs84 BETWEEN -80.0 AND -79.0
         AND c.lat_wgs84  BETWEEN  43.0 AND  44.0
        THEN ST_Transform(
                 ST_SetSRID(ST_MakePoint(c.long_wgs84, c.lat_wgs84), 4326),
                 26917
             )::geometry(Point, 26917)
        ELSE NULL
    END                                                        AS geom
FROM raw.traffic_collisions AS c
LEFT JOIN core.neighbourhoods AS n
    ON n.neighbourhood_id = TRIM(c.hood_158)
WHERE NULLIF(TRIM(c.event_uniq), '') IS NOT NULL
  AND UPPER(TRIM(c.pedestrian)) = 'YES'
  AND c.occ_date >= DATE '2022-01-01'
  AND c.occ_date <  DATE '2026-01-01'
ORDER BY TRIM(c.event_uniq), c.ogc_fid;

COMMIT;

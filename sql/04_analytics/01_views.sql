-- =============================================================================
-- Stage 04.01: Reusable Analytical Views
-- =============================================================================
-- All views read exclusively from the cleaned core schema (no raw.* leakage).
-- =============================================================================

-- 1. Core analytical subset: pedestrian-involved injury or fatal collisions
--    (4,416 unique events across 2022–2025; 4,323 injury, 94 fatal, 1 overlap).
CREATE OR REPLACE VIEW analytics.v_injury_fatal_collisions AS
SELECT
    event_id,
    collision_date,
    collision_year,
    collision_month,
    day_of_week,
    collision_hour,
    is_injury,
    fatalities,
    is_fatal,
    source_neighbourhood_id,
    neighbourhood_id,
    longitude,
    latitude,
    geom
FROM core.traffic_collisions
WHERE is_injury_or_fatal;

-- 2. Annual summary combining all-severity (Q2) and injury-or-fatal (A1/Q1) counts
CREATE OR REPLACE VIEW analytics.v_annual_summary AS
SELECT
    collision_year,
    COUNT(*)                                                          AS all_pedestrian_events,
    COUNT(*) FILTER (WHERE is_injury_or_fatal)                        AS injury_or_fatal_events,
    COUNT(*) FILTER (WHERE is_injury)                                 AS injury_events,
    COUNT(*) FILTER (WHERE is_fatal)                                  AS fatal_events,
    COUNT(*) FILTER (WHERE is_injury_or_fatal AND neighbourhood_id IS NULL) AS unassigned_events,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE is_fatal)
        / NULLIF(COUNT(*), 0),
        2
    )                                                                 AS pct_fatal_of_all,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE is_fatal)
        / NULLIF(COUNT(*) FILTER (WHERE is_injury_or_fatal), 0),
        2
    )                                                                 AS pct_fatal_of_injury_or_fatal
FROM core.traffic_collisions
GROUP BY collision_year
ORDER BY collision_year;

-- 3. Neighbourhood-level summary with spatial network denominators & rankings
--    Combines J1, S2, S3, and Q4 into a single authoritative analytical view.
CREATE OR REPLACE VIEW analytics.v_neighbourhood_metrics AS
WITH collision_counts AS (
    SELECT
        neighbourhood_id,
        COUNT(*)                                         AS injury_or_fatal_events,
        COUNT(*) FILTER (WHERE is_injury)                AS injury_events,
        COUNT(*) FILTER (WHERE is_fatal)                 AS fatal_events,
        COUNT(*) FILTER (WHERE is_injury AND collision_year = 2022) AS injury_2022,
        COUNT(*) FILTER (WHERE is_injury AND collision_year = 2023) AS injury_2023,
        COUNT(*) FILTER (WHERE is_injury AND collision_year = 2024) AS injury_2024,
        COUNT(*) FILTER (WHERE is_injury AND collision_year = 2025) AS injury_2025
    FROM analytics.v_injury_fatal_collisions
    WHERE neighbourhood_id IS NOT NULL
    GROUP BY neighbourhood_id
),
road_lengths AS (
    SELECT
        n.neighbourhood_id,
        SUM(ST_Length(ST_Intersection(n.geom, r.geom)))::numeric / 1000.0 AS total_centreline_km,
        SUM(ST_Length(ST_Intersection(n.geom, r.geom))) FILTER (
            WHERE fc.is_vehicular_road
        )::numeric / 1000.0 AS road_km
    FROM core.neighbourhoods AS n
    INNER JOIN core.centreline AS r
        ON ST_Intersects(n.geom, r.geom)
    INNER JOIN core.road_feature_classes AS fc
        ON fc.feature_code = r.feature_code
    GROUP BY n.neighbourhood_id
),
pedestrian_lengths AS (
    SELECT
        n.neighbourhood_id,
        SUM(ST_Length(ST_Intersection(n.geom, p.geom)))::numeric / 1000.0 AS pedestrian_network_km
    FROM core.neighbourhoods AS n
    INNER JOIN core.pedestrian_network AS p
        ON ST_Intersects(n.geom, p.geom)
    GROUP BY n.neighbourhood_id
),
signal_counts AS (
    SELECT
        n.neighbourhood_id,
        COUNT(s.signal_record_id) AS signals_interior
    FROM core.neighbourhoods AS n
    LEFT JOIN core.traffic_signals AS s
        ON ST_Within(s.geom, n.geom)
    GROUP BY n.neighbourhood_id
),
base AS (
    SELECT
        n.neighbourhood_id,
        n.neighbourhood_name,
        n.area_sq_km,
        n.geom,
        p.population,
        p.pct_age_0_14,
        p.pct_age_65_plus,
        p.median_household_income,
        COALESCE(c.injury_or_fatal_events, 0) AS injury_or_fatal_events,
        COALESCE(c.injury_events, 0)          AS injury_events,
        COALESCE(c.fatal_events, 0)           AS fatal_events,
        COALESCE(c.injury_2022, 0)            AS injury_2022,
        COALESCE(c.injury_2023, 0)            AS injury_2023,
        COALESCE(c.injury_2024, 0)            AS injury_2024,
        COALESCE(c.injury_2025, 0)            AS injury_2025,
        COALESCE(r.total_centreline_km, 0)    AS total_centreline_km,
        r.road_km,
        pl.pedestrian_network_km,
        COALESCE(sc.signals_interior, 0)      AS signals_interior,
        COALESCE(c.injury_events, 0) / NULLIF(r.road_km, 0)                  AS per_road_km_raw,
        COALESCE(c.injury_events, 0) / NULLIF(pl.pedestrian_network_km, 0)   AS per_ped_km_raw,
        1000.0 * COALESCE(c.injury_events, 0) / NULLIF(p.population, 0)      AS per_1000_residents_raw
    FROM core.neighbourhoods AS n
    LEFT JOIN core.neighbourhood_profiles AS p  USING (neighbourhood_id)
    LEFT JOIN collision_counts            AS c  USING (neighbourhood_id)
    LEFT JOIN road_lengths                AS r  USING (neighbourhood_id)
    LEFT JOIN pedestrian_lengths          AS pl USING (neighbourhood_id)
    LEFT JOIN signal_counts               AS sc USING (neighbourhood_id)
)
SELECT
    ROW_NUMBER() OVER (ORDER BY injury_events DESC, neighbourhood_id) AS raw_injury_rank,
    neighbourhood_id,
    neighbourhood_name,
    area_sq_km,
    population,
    pct_age_0_14,
    pct_age_65_plus,
    median_household_income,
    injury_or_fatal_events,
    injury_events,
    fatal_events,
    injury_2022,
    injury_2023,
    injury_2024,
    injury_2025,
    signals_interior,
    ROUND(total_centreline_km, 3)         AS total_centreline_km,
    ROUND(road_km, 3)                     AS road_km,
    ROUND(pedestrian_network_km, 3)       AS pedestrian_network_km,
    ROUND(per_road_km_raw, 3)             AS injury_events_per_road_km,
    CASE WHEN per_road_km_raw IS NOT NULL
         THEN RANK() OVER (ORDER BY per_road_km_raw DESC NULLS LAST)
    END                                   AS rank_per_road_km,
    ROUND(per_ped_km_raw, 3)              AS injury_events_per_ped_network_km,
    CASE WHEN per_ped_km_raw IS NOT NULL
         THEN RANK() OVER (ORDER BY per_ped_km_raw DESC NULLS LAST)
    END                                   AS rank_per_ped_network_km,
    ROUND(per_1000_residents_raw, 3)      AS injury_events_per_1000_residents,
    CASE WHEN per_1000_residents_raw IS NOT NULL
         THEN RANK() OVER (ORDER BY per_1000_residents_raw DESC NULLS LAST)
    END                                   AS rank_per_1000_residents,
    geom
FROM base;

-- 4. Top 10 vs Other 148 Neighbourhoods (Q5) — queries core.traffic_volume directly!
CREATE OR REPLACE VIEW analytics.v_top10_vs_rest AS
WITH grouped AS (
    SELECT
        neighbourhood_id,
        injury_events,
        population,
        pct_age_65_plus,
        median_household_income,
        CASE WHEN raw_injury_rank <= 10
             THEN 'Top 10'
             ELSE 'Other neighbourhoods'
        END AS report_group
    FROM analytics.v_neighbourhood_metrics
),
neighbourhood_summary AS (
    SELECT
        report_group,
        COUNT(*)                                    AS neighbourhoods,
        SUM(injury_events)                          AS injury_events,
        ROUND(AVG(population), 0)                   AS mean_population,
        ROUND(AVG(pct_age_65_plus), 2)              AS mean_pct_age_65_plus,
        ROUND(AVG(median_household_income), 0)      AS mean_of_neighbourhood_median_income_2020
    FROM grouped
    GROUP BY report_group
),
count_sessions AS (
    SELECT
        v.count_id,
        COUNT(v.volume_15min)                       AS volume_records,
        AVG(v.volume_15min)                         AS mean_vehicles_per_15min_direction,
        ST_Centroid(ST_Collect(v.geom))             AS geom
    FROM core.traffic_volume AS v
    WHERE v.time_start >= TIMESTAMP '2022-01-01 00:00:00'
      AND v.time_start <  TIMESTAMP '2026-01-01 00:00:00'
      AND v.geom IS NOT NULL
    GROUP BY v.count_id
    HAVING COUNT(DISTINCT (v.longitude, v.latitude)) = 1
       AND COUNT(v.volume_15min) > 0
),
traffic_summary AS (
    SELECT
        g.report_group,
        COUNT(DISTINCT g.neighbourhood_id)          AS neighbourhoods_with_sampled_traffic,
        COUNT(*)                                    AS sampled_sessions,
        SUM(cs.volume_records)                      AS sampled_volume_records,
        ROUND(
            (PERCENTILE_CONT(0.5) WITHIN GROUP (
                ORDER BY cs.mean_vehicles_per_15min_direction
            ))::numeric,
            1
        )                                           AS median_session_mean_vehicles_per_15min_direction
    FROM count_sessions AS cs
    INNER JOIN LATERAL (
        SELECT MIN(n.neighbourhood_id) AS neighbourhood_id
        FROM core.neighbourhoods AS n
        WHERE ST_Covers(n.geom, cs.geom)
        HAVING COUNT(*) = 1
    ) AS m ON TRUE
    INNER JOIN grouped AS g USING (neighbourhood_id)
    GROUP BY g.report_group
)
SELECT
    ns.report_group,
    ns.neighbourhoods,
    ns.injury_events,
    ns.mean_population,
    ns.mean_pct_age_65_plus,
    ns.mean_of_neighbourhood_median_income_2020,
    COALESCE(ts.neighbourhoods_with_sampled_traffic, 0) AS neighbourhoods_with_sampled_traffic,
    COALESCE(ts.sampled_sessions, 0)                    AS sampled_sessions,
    COALESCE(ts.sampled_volume_records, 0)              AS sampled_volume_records,
    ts.median_session_mean_vehicles_per_15min_direction
FROM neighbourhood_summary AS ns
LEFT JOIN traffic_summary AS ts USING (report_group)
ORDER BY ns.neighbourhoods;

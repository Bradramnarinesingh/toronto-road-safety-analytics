-- =============================================================================
-- Stage 04.04: Neighbourhood Rankings, Normalization & Coverage Joins (J1, J2, Q3–Q5)
-- =============================================================================

-- J1 / Q3 / Q4: Complete 158-neighbourhood comparison table
SELECT
    raw_injury_rank,
    neighbourhood_id,
    neighbourhood_name,
    population,
    pct_age_0_14,
    pct_age_65_plus,
    median_household_income,
    injury_or_fatal_events,
    injury_events,
    fatal_events,
    signals_interior,
    road_km,
    pedestrian_network_km,
    injury_events_per_road_km,
    rank_per_road_km,
    injury_events_per_ped_network_km,
    rank_per_ped_network_km,
    injury_events_per_1000_residents,
    rank_per_1000_residents
FROM analytics.v_neighbourhood_metrics
ORDER BY raw_injury_rank;

-- Q5: Top 10 injury-collision neighbourhoods vs remaining 148
SELECT *
FROM analytics.v_top10_vs_rest;

-- J2: Sampled traffic volume coverage by road segment (clean tabular output
--     without raw WKB hex blobs; uses typed TIMESTAMP min/max)
SELECT
    r.road_id,
    r.centreline_id,
    r.linear_name_full,
    r.feature_description,
    COUNT(*)                    AS observations,
    COUNT(DISTINCT v.count_id)  AS distinct_sessions,
    MIN(v.time_start)           AS first_observation_start,
    MAX(v.time_start)           AS last_observation_start,
    ROUND(AVG(v.volume_15min), 1) AS mean_volume_15min
FROM core.centreline AS r
INNER JOIN core.traffic_volume AS v
    USING (road_id)
GROUP BY r.road_id, r.centreline_id, r.linear_name_full, r.feature_description
ORDER BY r.road_id;

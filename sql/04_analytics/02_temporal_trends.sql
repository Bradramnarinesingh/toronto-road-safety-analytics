-- =============================================================================
-- Stage 04.02: Temporal Trends & Outcome Severity Queries (A1, A2, Q1, Q2 + Seasonality)
-- =============================================================================

-- A1 / Q1 / Q2: Annual pedestrian-involved collisions, injury counts, fatal share
SELECT
    COALESCE(collision_year::text, 'Total') AS collision_year,
    SUM(all_pedestrian_events)              AS all_pedestrian_events,
    SUM(injury_or_fatal_events)             AS injury_or_fatal_events,
    SUM(injury_events)                      AS injury_events,
    SUM(fatal_events)                       AS fatal_events,
    SUM(unassigned_events)                  AS unassigned_events,
    ROUND(100.0 * SUM(fatal_events) / NULLIF(SUM(all_pedestrian_events), 0), 2)
                                            AS pct_fatal_of_all,
    ROUND(100.0 * SUM(fatal_events) / NULLIF(SUM(injury_or_fatal_events), 0), 2)
                                            AS pct_fatal_of_injury_or_fatal
FROM analytics.v_annual_summary
GROUP BY GROUPING SETS ((collision_year), ())
ORDER BY collision_year NULLS LAST;

-- A2: Outcome overlap check (verifies mutual exclusivity cannot be assumed)
SELECT
    is_injury,
    is_fatal,
    COUNT(*) AS events
FROM analytics.v_injury_fatal_collisions
GROUP BY is_injury, is_fatal
ORDER BY is_injury, is_fatal;

-- Monthly seasonality across 2022–2025 (highlights Q4 dark-commute peak)
SELECT
    collision_month,
    TO_CHAR(TO_DATE(collision_month::text, 'MM'), 'Mon') AS month_name,
    COUNT(*)                                             AS injury_or_fatal_events,
    COUNT(*) FILTER (WHERE is_injury)                    AS injury_events,
    COUNT(*) FILTER (WHERE is_fatal)                     AS fatal_events
FROM analytics.v_injury_fatal_collisions
GROUP BY collision_month
ORDER BY collision_month;

-- Day-of-week distribution
SELECT
    day_of_week,
    COUNT(*)                          AS injury_or_fatal_events,
    COUNT(*) FILTER (WHERE is_injury) AS injury_events,
    COUNT(*) FILTER (WHERE is_fatal)  AS fatal_events
FROM analytics.v_injury_fatal_collisions
GROUP BY day_of_week
ORDER BY CASE day_of_week
    WHEN 'Monday'    THEN 1
    WHEN 'Tuesday'   THEN 2
    WHEN 'Wednesday' THEN 3
    WHEN 'Thursday'  THEN 4
    WHEN 'Friday'    THEN 5
    WHEN 'Saturday'  THEN 6
    WHEN 'Sunday'    THEN 7
    ELSE 8
END;

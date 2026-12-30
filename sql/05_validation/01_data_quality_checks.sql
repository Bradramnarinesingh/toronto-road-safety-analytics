-- =============================================================================
-- Stage 05.01: Automated SQL Data-Quality Validation Suite
-- =============================================================================
-- Executes deterministic relational, spatial, temporal, and analytical
-- reconciliation assertions against core and analytics schemas.
-- Results are persisted in qa.validation_results; any critical failure raises
-- an exception to fail CI/ETL pipelines loudly.
-- =============================================================================

DROP TABLE IF EXISTS qa.validation_results;
CREATE TABLE qa.validation_results (
    check_id     SERIAL PRIMARY KEY,
    check_name   TEXT NOT NULL,
    category     TEXT NOT NULL,
    passed       BOOLEAN NOT NULL,
    observed     TEXT NOT NULL,
    expected     TEXT NOT NULL,
    severity     TEXT NOT NULL CHECK (severity IN ('CRITICAL', 'WARNING')),
    checked_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DO $$
DECLARE
    v_hoods          INTEGER;
    v_profiles       INTEGER;
    v_invalid_geom   INTEGER;
    v_wrong_srid     INTEGER;
    v_all_ped        INTEGER;
    v_inj_fatal      INTEGER;
    v_injury         INTEGER;
    v_fatal          INTEGER;
    v_overlap        INTEGER;
    v_unassigned     INTEGER;
    v_linked_sum     INTEGER;
    v_bad_intervals  INTEGER;
    v_gist_indexes   INTEGER;
    v_critical_fails INTEGER;
BEGIN
    -- 1. Core entity completeness
    SELECT COUNT(*) INTO v_hoods FROM core.neighbourhoods;
    INSERT INTO qa.validation_results (check_name, category, passed, observed, expected, severity)
    VALUES ('neighbourhood_count', 'completeness', v_hoods = 158, v_hoods::text, '158', 'CRITICAL');

    SELECT COUNT(*) INTO v_profiles FROM core.neighbourhood_profiles;
    INSERT INTO qa.validation_results (check_name, category, passed, observed, expected, severity)
    VALUES ('census_profile_1to1_match', 'referential_integrity', v_profiles = v_hoods, v_profiles::text, v_hoods::text, 'CRITICAL');

    -- 2. Spatial validity & CRS standardization (EPSG:26917)
    SELECT
        (SELECT COUNT(*) FROM core.neighbourhoods WHERE NOT ST_IsValid(geom) OR ST_IsEmpty(geom))
      + (SELECT COUNT(*) FROM core.centreline WHERE NOT ST_IsValid(geom) OR ST_IsEmpty(geom))
      + (SELECT COUNT(*) FROM core.traffic_signals WHERE NOT ST_IsValid(geom) OR ST_IsEmpty(geom))
      + (SELECT COUNT(*) FROM core.pedestrian_network WHERE NOT ST_IsValid(geom) OR ST_IsEmpty(geom))
      + (SELECT COUNT(*) FROM core.traffic_collisions WHERE geom IS NOT NULL AND (NOT ST_IsValid(geom) OR ST_IsEmpty(geom)))
    INTO v_invalid_geom;

    INSERT INTO qa.validation_results (check_name, category, passed, observed, expected, severity)
    VALUES ('all_geometries_valid_and_nonempty', 'spatial', v_invalid_geom = 0, v_invalid_geom::text, '0', 'CRITICAL');

    SELECT
        (SELECT COUNT(*) FROM core.neighbourhoods WHERE ST_SRID(geom) <> 26917)
      + (SELECT COUNT(*) FROM core.centreline WHERE ST_SRID(geom) <> 26917)
      + (SELECT COUNT(*) FROM core.traffic_signals WHERE ST_SRID(geom) <> 26917)
      + (SELECT COUNT(*) FROM core.pedestrian_network WHERE ST_SRID(geom) <> 26917)
      + (SELECT COUNT(*) FROM core.traffic_collisions WHERE geom IS NOT NULL AND ST_SRID(geom) <> 26917)
    INTO v_wrong_srid;

    INSERT INTO qa.validation_results (check_name, category, passed, observed, expected, severity)
    VALUES ('all_geometries_epsg_26917', 'spatial', v_wrong_srid = 0, v_wrong_srid::text, '0', 'CRITICAL');

    -- 3. Collision counts & cross-query reconciliation (A1, A2, J1, Q2)
    SELECT COUNT(*) INTO v_all_ped FROM core.traffic_collisions;
    INSERT INTO qa.validation_results (check_name, category, passed, observed, expected, severity)
    VALUES ('all_pedestrian_collisions_2022_2025', 'reconciliation', v_all_ped = 6020, v_all_ped::text, '6020', 'CRITICAL');

    SELECT
        COUNT(*),
        COUNT(*) FILTER (WHERE is_injury),
        COUNT(*) FILTER (WHERE is_fatal),
        COUNT(*) FILTER (WHERE is_injury AND is_fatal),
        COUNT(*) FILTER (WHERE neighbourhood_id IS NULL)
    INTO v_inj_fatal, v_injury, v_fatal, v_overlap, v_unassigned
    FROM analytics.v_injury_fatal_collisions;

    INSERT INTO qa.validation_results (check_name, category, passed, observed, expected, severity)
    VALUES
        ('injury_or_fatal_total', 'reconciliation', v_inj_fatal = 4416, v_inj_fatal::text, '4416', 'CRITICAL'),
        ('injury_events_total',   'reconciliation', v_injury = 4323,    v_injury::text,    '4323', 'CRITICAL'),
        ('fatal_events_total',    'reconciliation', v_fatal = 94,       v_fatal::text,     '94',   'CRITICAL'),
        ('severity_overlap_identity', 'reconciliation', (v_injury + v_fatal - v_overlap) = v_inj_fatal,
            format('%s + %s - %s = %s', v_injury, v_fatal, v_overlap, v_injury + v_fatal - v_overlap),
            v_inj_fatal::text, 'CRITICAL'),
        ('unassigned_nsa_events', 'reconciliation', v_unassigned = 242, v_unassigned::text, '242', 'CRITICAL');

    SELECT SUM(injury_or_fatal_events) INTO v_linked_sum FROM analytics.v_neighbourhood_metrics;
    INSERT INTO qa.validation_results (check_name, category, passed, observed, expected, severity)
    VALUES ('linked_plus_unassigned_equals_total', 'reconciliation',
            (v_linked_sum + v_unassigned) = v_inj_fatal,
            format('%s + %s = %s', v_linked_sum, v_unassigned, v_linked_sum + v_unassigned),
            v_inj_fatal::text, 'CRITICAL');

    -- 4. Traffic volume timestamp integrity
    SELECT COUNT(*) INTO v_bad_intervals
    FROM core.traffic_volume
    WHERE time_end < time_start OR time_start IS NULL;

    INSERT INTO qa.validation_results (check_name, category, passed, observed, expected, severity)
    VALUES ('traffic_volume_valid_timestamps', 'temporal', v_bad_intervals = 0, v_bad_intervals::text, '0', 'CRITICAL');

    -- 5. Spatial index presence check
    SELECT COUNT(*) INTO v_gist_indexes
    FROM pg_indexes
    WHERE schemaname = 'core' AND indexdef ILIKE '%USING gist%';

    INSERT INTO qa.validation_results (check_name, category, passed, observed, expected, severity)
    VALUES ('core_gist_spatial_indexes_present', 'performance', v_gist_indexes >= 5, v_gist_indexes::text, '>= 5', 'CRITICAL');

    -- Fail loudly if any CRITICAL check failed
    SELECT COUNT(*) INTO v_critical_fails
    FROM qa.validation_results
    WHERE severity = 'CRITICAL' AND NOT passed;

    IF v_critical_fails > 0 THEN
        RAISE EXCEPTION 'Data-quality validation failed: % critical check(s) did not pass. Inspect qa.validation_results.', v_critical_fails;
    END IF;
END $$;

SELECT check_id, category, check_name, passed, observed, expected, severity
FROM qa.validation_results
ORDER BY check_id;

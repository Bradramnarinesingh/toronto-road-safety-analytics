-- =============================================================================
-- Stage 01.01: Core Relational & Spatial Schema DDL
-- =============================================================================
-- Projection standard: NAD83 / UTM zone 17N (EPSG:26917) for metric distance
-- and length calculations across all five spatial layers.
--
-- Key schema improvements over the original academic build:
--   1. Dedicated core.road_feature_classes lookup table replacing undocumented
--      integer codes in Q4.
--   2. Explicit PostGIS geometry subtypes (MultiPolygon, MultiLineString, Point)
--      instead of generic Geometry(Geometry, 26917).
--   3. Typed BOOLEAN severity/involvement flags, INTEGER fatality counts with
--      CHECK constraints, and STORED generated columns (is_fatal,
--      is_injury_or_fatal) enabling Q2 to query core without leaking into raw.
--   4. Typed TIMESTAMP WITHOUT TIME ZONE columns and Point geometry on
--      core.traffic_volume, eliminating lexicographical text date comparisons
--      and raw-table joins in Q5.
--   5. Human-readable centreline column names (linear_name_full,
--      linear_name_full_legal) replacing truncated shapefile names.
-- =============================================================================

SET search_path TO core, public;

-- Drop in dependency order so the schema rebuild is cleanly idempotent.
DROP TABLE IF EXISTS core.traffic_volume CASCADE;
DROP TABLE IF EXISTS core.pedestrian_network CASCADE;
DROP TABLE IF EXISTS core.traffic_signals CASCADE;
DROP TABLE IF EXISTS core.traffic_collisions CASCADE;
DROP TABLE IF EXISTS core.centreline CASCADE;
DROP TABLE IF EXISTS core.road_feature_classes CASCADE;
DROP TABLE IF EXISTS core.neighbourhood_profiles CASCADE;
DROP TABLE IF EXISTS core.neighbourhoods CASCADE;

-- 1. Toronto 158-Neighbourhood Reporting Polygons
CREATE TABLE core.neighbourhoods (
    neighbourhood_id   VARCHAR(3) PRIMARY KEY,
    neighbourhood_name VARCHAR(100) NOT NULL,
    area_sq_km         NUMERIC(10, 4) NOT NULL CHECK (area_sq_km > 0),
    geom               geometry(MultiPolygon, 26917) NOT NULL
);

COMMENT ON TABLE core.neighbourhoods IS
    'City of Toronto 158-neighbourhood administrative boundaries in EPSG:26917.';

-- 2. 2021 Census Neighbourhood Demographic Profiles (1:1 with neighbourhoods)
CREATE TABLE core.neighbourhood_profiles (
    neighbourhood_id        VARCHAR(3) PRIMARY KEY
                            REFERENCES core.neighbourhoods (neighbourhood_id)
                            ON DELETE RESTRICT,
    population              INTEGER NOT NULL CHECK (population > 0),
    pct_age_0_14            NUMERIC(6, 3) NOT NULL CHECK (pct_age_0_14 BETWEEN 0 AND 100),
    pct_age_65_plus         NUMERIC(6, 3) NOT NULL CHECK (pct_age_65_plus BETWEEN 0 AND 100),
    median_household_income NUMERIC(12, 2) NOT NULL CHECK (median_household_income > 0),
    census_year             SMALLINT NOT NULL DEFAULT 2021
);

COMMENT ON TABLE core.neighbourhood_profiles IS
    'Reshaped 2021 Statistics Canada / City of Toronto census profiles (income reference year: 2020).';

-- 3. Reference Lookup for Toronto Centreline (TCL) Feature Codes
CREATE TABLE core.road_feature_classes (
    feature_code        INTEGER PRIMARY KEY,
    feature_description VARCHAR(80) NOT NULL,
    is_vehicular_road   BOOLEAN NOT NULL
);

COMMENT ON TABLE core.road_feature_classes IS
    'City of Toronto Centreline feature code taxonomy distinguishing vehicular roads (used in Q4 normalization) from trails, railways, waterways, and pending lines.';

INSERT INTO core.road_feature_classes (feature_code, feature_description, is_vehicular_road) VALUES
    (201100, 'Expressway', TRUE),
    (201101, 'Expressway Ramp', TRUE),
    (201200, 'Major Arterial', TRUE),
    (201201, 'Major Arterial Ramp', TRUE),
    (201300, 'Minor Arterial', TRUE),
    (201301, 'Minor Arterial Ramp', TRUE),
    (201400, 'Collector', TRUE),
    (201401, 'Collector Ramp', TRUE),
    (201500, 'Local', TRUE),
    (201600, 'Other', TRUE),
    (201601, 'Other Ramp', TRUE),
    (201700, 'Laneway', TRUE),
    (201800, 'Pending', FALSE),
    (201801, 'Busway', TRUE),
    (201803, 'Access Road', TRUE),
    (202001, 'Major Railway', FALSE),
    (202002, 'Minor Railway', FALSE),
    (203001, 'River', FALSE),
    (203002, 'Creek/Tributary', FALSE),
    (204001, 'Trail', FALSE),
    (204002, 'Walkway', FALSE),
    (205001, 'Hydro Line', FALSE),
    (206001, 'Major Shoreline', FALSE),
    (206002, 'Minor Shoreline (Land locked)', FALSE),
    (207001, 'Geostatistical line', FALSE),
    (208001, 'Ferry Route', FALSE);

-- 4. Toronto Centreline (TCL) Road & Linear Network
CREATE TABLE core.centreline (
    road_id                INTEGER PRIMARY KEY,
    centreline_id          BIGINT NOT NULL,
    linear_name_full       VARCHAR(80),
    linear_name_full_legal VARCHAR(80),
    feature_code           INTEGER NOT NULL
                           REFERENCES core.road_feature_classes (feature_code),
    feature_description    VARCHAR(80),
    from_intersection_id   BIGINT,
    to_intersection_id     BIGINT,
    geom                   geometry(MultiLineString, 26917) NOT NULL
);

COMMENT ON TABLE core.centreline IS
    'City of Toronto Centreline Version 2 linear network segments in EPSG:26917.';

-- 5. Pedestrian-Involved Motor Vehicle Collisions (2022–2025, all severities)
-- Storing all 6,020 pedestrian-involved events (with generated severity flags)
-- eliminates raw-schema dependencies in Q2 while keeping the 4,416 injury-or-fatal
-- analytical subset cleanly accessible via analytics.v_injury_fatal_collisions.
CREATE TABLE core.traffic_collisions (
    event_id                VARCHAR(17) PRIMARY KEY,
    collision_date          DATE NOT NULL CHECK (collision_date >= DATE '2022-01-01' AND collision_date < DATE '2026-01-01'),
    collision_year          SMALLINT NOT NULL CHECK (collision_year BETWEEN 2022 AND 2025),
    collision_month         SMALLINT NOT NULL CHECK (collision_month BETWEEN 1 AND 12),
    day_of_week             VARCHAR(10),
    collision_hour          SMALLINT CHECK (collision_hour IS NULL OR collision_hour BETWEEN 0 AND 23),
    is_pedestrian           BOOLEAN NOT NULL CHECK (is_pedestrian = TRUE),
    is_injury               BOOLEAN NOT NULL,
    fatalities              INTEGER NOT NULL DEFAULT 0 CHECK (fatalities >= 0),
    is_fatal                BOOLEAN GENERATED ALWAYS AS (fatalities > 0) STORED,
    is_injury_or_fatal      BOOLEAN GENERATED ALWAYS AS (is_injury OR fatalities > 0) STORED,
    source_neighbourhood_id VARCHAR(10),
    neighbourhood_id        VARCHAR(3)
                            REFERENCES core.neighbourhoods (neighbourhood_id)
                            ON DELETE RESTRICT,
    longitude               NUMERIC(18, 11),
    latitude                NUMERIC(18, 11),
    geom                    geometry(Point, 26917)
);

COMMENT ON TABLE core.traffic_collisions IS
    'Deduplicated Toronto Police Service pedestrian-involved collision events (2022–2025). Published coordinates are privacy-offset toward nearby intersections; neighbourhood summaries join on published HOOD_158 code.';

-- 6. City of Toronto Traffic Signals
CREATE TABLE core.traffic_signals (
    signal_record_id INTEGER PRIMARY KEY,
    signal_id        VARCHAR(80),
    main_street      VARCHAR(80),
    side_street_1    VARCHAR(80),
    side_street_2    VARCHAR(80),
    midblock_route   VARCHAR(80),
    node_id          BIGINT,
    neighbourhood_id VARCHAR(3)
                     REFERENCES core.neighbourhoods (neighbourhood_id)
                     ON DELETE RESTRICT,
    geom             geometry(Point, 26917) NOT NULL
);

COMMENT ON TABLE core.traffic_signals IS
    'City of Toronto traffic signal inventory in EPSG:26917. neighbourhood_id is assigned only when exactly one neighbourhood polygon covers the point.';

-- 7. City of Toronto Pedestrian Network (Sidewalks & Crossings)
CREATE TABLE core.pedestrian_network (
    pedestrian_feature_id BIGINT PRIMARY KEY,
    source_object_id      TEXT,
    road_type             TEXT,
    sidewalk_description  TEXT,
    crosswalk             TEXT,
    crosswalk_type        TEXT,
    signal_id             TEXT,
    px_type               TEXT,
    signal_record_id      INTEGER
                          REFERENCES core.traffic_signals (signal_record_id)
                          ON DELETE RESTRICT,
    geom                  geometry(MultiLineString, 26917) NOT NULL
);

COMMENT ON TABLE core.pedestrian_network IS
    'City of Toronto pedestrian network MultiLineStrings in EPSG:26917, linked to traffic_signals when trimmed PX code uniquely matches one signal record.';

-- 8. Sampled Midblock 15-Minute Traffic Volume Observations
CREATE TABLE core.traffic_volume (
    observation_id BIGINT PRIMARY KEY,
    source_id      TEXT,
    count_id       TEXT NOT NULL,
    location_name  TEXT,
    centreline_id  BIGINT,
    road_id        INTEGER
                   REFERENCES core.centreline (road_id)
                   ON DELETE RESTRICT,
    time_start     TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    time_end       TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    direction      VARCHAR(20),
    volume_15min   INTEGER CHECK (volume_15min IS NULL OR volume_15min >= 0),
    longitude      DOUBLE PRECISION,
    latitude       DOUBLE PRECISION,
    geom           geometry(Point, 26917),
    CONSTRAINT chk_traffic_volume_interval CHECK (time_end >= time_start)
);

COMMENT ON TABLE core.traffic_volume IS
    'Sampled 15-minute direction-specific midblock vehicle volume observations (Apr 2021 – Aug 2022). Contextual sample only; does not supply a citywide 2022–2025 exposure denominator.';

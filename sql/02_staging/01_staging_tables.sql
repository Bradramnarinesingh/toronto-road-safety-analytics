-- =============================================================================
-- Stage 02.01: Raw Staging Tables for CSV Sources
-- =============================================================================
-- Shapefile staging tables (raw.neighbourhoods, raw.centreline,
-- raw.traffic_signals, raw.traffic_collisions) are created by ogr2ogr during
-- ingestion. This script creates clean staging tables for the three CSV files.
-- =============================================================================

DROP TABLE IF EXISTS raw.pedestrian_network CASCADE;
CREATE TABLE raw.pedestrian_network (
    source_row_id        BIGSERIAL PRIMARY KEY,
    _id                  TEXT,
    objectid             TEXT,
    road_type            TEXT,
    sidewalk_code        TEXT,
    sidewalk_description TEXT,
    crosswalk            TEXT,
    crosswalk_type       TEXT,
    px                   TEXT,
    px_type              TEXT,
    length               TEXT,
    geometry             TEXT
);

DROP TABLE IF EXISTS raw.traffic_volume CASCADE;
CREATE TABLE raw.traffic_volume (
    source_row_id BIGSERIAL PRIMARY KEY,
    id            TEXT,
    count_id      TEXT,
    location_name TEXT,
    longitude     TEXT,
    latitude      TEXT,
    centreline_id TEXT,
    time_start    TEXT,
    time_end      TEXT,
    direction     TEXT,
    volume_15min  TEXT
);

DROP TABLE IF EXISTS raw.profiles_wide CASCADE;
DO $$
DECLARE
    col_defs TEXT;
BEGIN
    SELECT string_agg(format('c%s TEXT', n), ', ' ORDER BY n)
      INTO col_defs
      FROM generate_series(1, 158) AS n;

    EXECUTE format('CREATE TABLE raw.profiles_wide (label TEXT, %s);', col_defs);
END $$;

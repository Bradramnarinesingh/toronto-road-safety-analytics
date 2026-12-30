-- =============================================================================
-- Stage 03.04: Spatial (GiST) & Relational (B-tree) Indexes + Planner Statistics
-- =============================================================================
-- Combines the 5 core GiST spatial indexes with B-tree indexes on foreign keys,
-- temporal filter keys, and road feature codes (which were missing in the
-- original academic schema), plus partial indexes on the injury-or-fatal subset.
-- =============================================================================

-- Spatial GiST indexes (EPSG:26917)
CREATE INDEX IF NOT EXISTS idx_neighbourhoods_geom
    ON core.neighbourhoods USING GIST (geom);

CREATE INDEX IF NOT EXISTS idx_centreline_geom
    ON core.centreline USING GIST (geom);

CREATE INDEX IF NOT EXISTS idx_traffic_collisions_geom
    ON core.traffic_collisions USING GIST (geom)
    WHERE geom IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_traffic_signals_geom
    ON core.traffic_signals USING GIST (geom);

CREATE INDEX IF NOT EXISTS idx_pedestrian_network_geom
    ON core.pedestrian_network USING GIST (geom);

CREATE INDEX IF NOT EXISTS idx_traffic_volume_geom
    ON core.traffic_volume USING GIST (geom)
    WHERE geom IS NOT NULL;

-- Relational B-tree indexes on foreign keys and analytical filter columns
CREATE INDEX IF NOT EXISTS idx_traffic_collisions_neighbourhood_id
    ON core.traffic_collisions (neighbourhood_id);

CREATE INDEX IF NOT EXISTS idx_traffic_collisions_year_severity
    ON core.traffic_collisions (collision_year, is_injury, is_fatal)
    WHERE is_injury_or_fatal;

CREATE INDEX IF NOT EXISTS idx_centreline_feature_code
    ON core.centreline (feature_code);

CREATE INDEX IF NOT EXISTS idx_traffic_signals_neighbourhood_id
    ON core.traffic_signals (neighbourhood_id);

CREATE INDEX IF NOT EXISTS idx_pedestrian_network_signal_record_id
    ON core.pedestrian_network (signal_record_id)
    WHERE signal_record_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_traffic_volume_road_time
    ON core.traffic_volume (road_id, time_start);

CREATE INDEX IF NOT EXISTS idx_traffic_volume_count_id
    ON core.traffic_volume (count_id);

-- Refresh query planner statistics across all core tables
ANALYZE core.neighbourhoods;
ANALYZE core.neighbourhood_profiles;
ANALYZE core.road_feature_classes;
ANALYZE core.centreline;
ANALYZE core.traffic_collisions;
ANALYZE core.traffic_signals;
ANALYZE core.pedestrian_network;
ANALYZE core.traffic_volume;

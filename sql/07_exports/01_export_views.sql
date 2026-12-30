-- =============================================================================
-- Stage 07.01: Web-Ready GeoJSON & JSON Export Views
-- =============================================================================
-- Produces lightweight WGS84 (EPSG:4326) GeoJSON optimized for browser
-- consumption in the Next.js portfolio (topology-preserving simplification at
-- 15 m tolerance in EPSG:26917 prior to WGS84 transform, plus 5-decimal
-- coordinate precision ~1.1 m).
-- =============================================================================

CREATE OR REPLACE VIEW analytics.v_neighbourhoods_geojson AS
SELECT jsonb_build_object(
    'type', 'FeatureCollection',
    'features', jsonb_agg(
        jsonb_build_object(
            'type', 'Feature',
            'id', m.neighbourhood_id,
            'geometry', ST_AsGeoJSON(
                ST_Transform(
                    ST_SimplifyPreserveTopology(m.geom, 15.0),
                    4326
                ),
                5
            )::jsonb,
            'properties', jsonb_build_object(
                'neighbourhood_id', m.neighbourhood_id,
                'neighbourhood_name', m.neighbourhood_name,
                'raw_injury_rank', m.raw_injury_rank,
                'area_sq_km', m.area_sq_km,
                'population', m.population,
                'pct_age_0_14', m.pct_age_0_14,
                'pct_age_65_plus', m.pct_age_65_plus,
                'median_household_income', m.median_household_income,
                'injury_or_fatal_events', m.injury_or_fatal_events,
                'injury_events', m.injury_events,
                'fatal_events', m.fatal_events,
                'injury_by_year', jsonb_build_object(
                    '2022', m.injury_2022,
                    '2023', m.injury_2023,
                    '2024', m.injury_2024,
                    '2025', m.injury_2025
                ),
                'signals_interior', m.signals_interior,
                'road_km', m.road_km,
                'pedestrian_network_km', m.pedestrian_network_km,
                'injury_events_per_road_km', m.injury_events_per_road_km,
                'rank_per_road_km', m.rank_per_road_km,
                'injury_events_per_ped_network_km', m.injury_events_per_ped_network_km,
                'rank_per_ped_network_km', m.rank_per_ped_network_km,
                'injury_events_per_1000_residents', m.injury_events_per_1000_residents,
                'rank_per_1000_residents', m.rank_per_1000_residents
            )
        )
        ORDER BY m.neighbourhood_id
    )
) AS geojson
FROM analytics.v_neighbourhood_metrics AS m;

"""Live PostgreSQL 16 + PostGIS 3.4 integration tests.

Runs automatically in Docker and GitHub Actions CI when DATABASE_URL is configured.
Skipped gracefully when executed in an offline environment without PostgreSQL.
"""

from __future__ import annotations

import os
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = REPO_ROOT / "sql"
DATABASE_URL = os.environ.get("DATABASE_URL")


@unittest.skipUnless(DATABASE_URL, "DATABASE_URL not set; skipping live PostGIS integration tests.")
class TestPostGISIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import psycopg  # type: ignore

        cls.conn = psycopg.connect(DATABASE_URL)
        with cls.conn.cursor() as cur:
            for rel in (
                "01_schema/00_extensions_and_schemas.sql",
                "01_schema/01_core_tables.sql",
                "02_staging/01_staging_tables.sql",
                "03_core/04_indexes_and_analyze.sql",
                "04_analytics/01_views.sql",
                "07_exports/01_export_views.sql",
            ):
                cur.execute((SQL_DIR / rel).read_text(encoding="utf-8"))
        cls.conn.commit()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.conn.close()

    def test_synthetic_toronto_spatial_pipeline_end_to_end(self) -> None:
        with self.conn.cursor() as cur:
            # Seed 2 synthetic Toronto polygons in EPSG:26917 (near Yonge & Dundas)
            cur.execute(
                """
                INSERT INTO core.neighbourhoods (neighbourhood_id, neighbourhood_name, area_sq_km, geom)
                VALUES
                  ('170', 'Yonge-Bay Corridor', 1.5000,
                   ST_Multi(ST_MakeEnvelope(629000, 4834000, 630500, 4835000, 26917))),
                  ('119', 'Wexford/Maryvale', 4.0000,
                   ST_Multi(ST_MakeEnvelope(635000, 4844000, 637000, 4846000, 26917)));

                INSERT INTO core.neighbourhood_profiles
                  (neighbourhood_id, population, pct_age_0_14, pct_age_65_plus, median_household_income)
                VALUES
                  ('170', 12645, 7.5, 11.2, 85000),
                  ('119', 28345, 15.1, 18.4, 78000);

                INSERT INTO core.centreline
                  (road_id, centreline_id, linear_name_full, feature_code, feature_description, geom)
                VALUES
                  (1, 1001, 'Yonge St', 201200, 'Major Arterial',
                   ST_Multi(ST_SetSRID(ST_MakeLine(ST_MakePoint(629500, 4834100), ST_MakePoint(629500, 4834900)), 26917))),
                  (2, 1002, 'Lawrence Ave E', 201200, 'Major Arterial',
                   ST_Multi(ST_SetSRID(ST_MakeLine(ST_MakePoint(635200, 4845000), ST_MakePoint(636800, 4845000)), 26917)));

                INSERT INTO core.traffic_signals (signal_record_id, signal_id, main_street, neighbourhood_id, geom)
                VALUES
                  (1, 'PX001', 'Yonge St', '170', ST_SetSRID(ST_MakePoint(629500, 4834500), 26917));

                INSERT INTO core.pedestrian_network (pedestrian_feature_id, signal_id, signal_record_id, geom)
                VALUES
                  (1, 'PX001', 1, ST_Multi(ST_SetSRID(ST_MakeLine(ST_MakePoint(629505, 4834500), ST_MakePoint(629520, 4834500)), 26917)));

                INSERT INTO core.traffic_collisions
                  (event_id, collision_date, collision_year, collision_month, day_of_week,
                   is_pedestrian, is_injury, fatalities, source_neighbourhood_id, neighbourhood_id, geom)
                VALUES
                  ('EV001', DATE '2024-10-15', 2024, 10, 'Tuesday', TRUE, TRUE, 0, '170', '170',
                   ST_SetSRID(ST_MakePoint(629500, 4834500), 26917)),
                  ('EV002', DATE '2024-11-01', 2024, 11, 'Friday', TRUE, TRUE, 1, '119', '119',
                   ST_SetSRID(ST_MakePoint(636000, 4845000), 26917)),
                  ('EV003', DATE '2024-12-01', 2024, 12, 'Sunday', TRUE, FALSE, 0, '119', '119',
                   ST_SetSRID(ST_MakePoint(636000, 4845000), 26917));
                """
            )
            self.conn.commit()

            # Verify generated columns & v_injury_fatal_collisions excludes property-damage-only EV003
            cur.execute("SELECT COUNT(*) FROM core.traffic_collisions;")
            self.assertEqual(cur.fetchone()[0], 3)

            cur.execute("SELECT COUNT(*) FROM analytics.v_injury_fatal_collisions;")
            self.assertEqual(cur.fetchone()[0], 2)

            # Verify normalized spatial view computes road_km & rankings cleanly
            cur.execute(
                "SELECT neighbourhood_id, road_km, signals_interior, injury_events "
                "FROM analytics.v_neighbourhood_metrics ORDER BY neighbourhood_id;"
            )
            rows = cur.fetchall()
            self.assertEqual(len(rows), 2)
            # 119 has 1.6 km road, 0 signals, 1 injury
            self.assertEqual(rows[0][0], "119")
            self.assertAlmostEqual(float(rows[0][1]), 1.6, places=2)
            # 170 has 0.8 km road, 1 signal, 1 injury
            self.assertEqual(rows[1][0], "170")
            self.assertAlmostEqual(float(rows[1][1]), 0.8, places=2)
            self.assertEqual(rows[1][2], 1)

            # Verify SQL GeoJSON export view returns valid WGS84 FeatureCollection
            cur.execute("SELECT geojson->>'type', jsonb_array_length(geojson->'features') FROM analytics.v_neighbourhoods_geojson;")
            gtype, count = cur.fetchone()
            self.assertEqual(gtype, "FeatureCollection")
            self.assertEqual(count, 2)

            # Verify GiST spatial indexes exist in pg_indexes
            cur.execute(
                "SELECT COUNT(*) FROM pg_indexes WHERE schemaname = 'core' AND indexdef ILIKE '%USING gist%';"
            )
            self.assertGreaterEqual(cur.fetchone()[0], 5)


if __name__ == "__main__":
    unittest.main()

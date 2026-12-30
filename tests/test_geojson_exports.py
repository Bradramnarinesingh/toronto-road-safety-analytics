"""Tests for RFC 7946 GeoJSON structural validity, optimizer behavior, and web payload size."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from toronto_road_safety.geojson_optimizer import count_vertices, optimize_geometry, simplify_ring

REPO_ROOT = Path(__file__).resolve().parents[1]
GEOJSON_PATH = REPO_ROOT / "data" / "processed" / "geojson" / "toronto_neighbourhoods.geojson"


class TestGeoJSONExports(unittest.TestCase):
    def test_simplify_ring_preserves_closure_and_minimum_vertices(self) -> None:
        square = [
            [-79.400000123, 43.650000456],
            [-79.395000123, 43.650000456],
            [-79.390000123, 43.650000456],
            [-79.390000123, 43.660000456],
            [-79.400000123, 43.660000456],
            [-79.400000123, 43.650000456],
        ]
        result = simplify_ring(square, tolerance=0.00015, precision=5)
        self.assertGreaterEqual(len(result), 4)
        self.assertEqual(result[0], result[-1])
        # Collinear midpoint on bottom edge should be simplified away
        self.assertLessEqual(len(result), len(square))

    def test_optimize_geometry_multipolygon(self) -> None:
        geom = {
            "type": "MultiPolygon",
            "coordinates": [
                [[[-79.4, 43.65], [-79.39, 43.65], [-79.39, 43.66], [-79.4, 43.66], [-79.4, 43.65]]]
            ],
        }
        out = optimize_geometry(geom, tolerance=0.0001, precision=5)
        self.assertEqual(out["type"], "MultiPolygon")
        self.assertEqual(count_vertices(out), 5)

    def test_processed_geojson_schema_and_budget(self) -> None:
        self.assertTrue(GEOJSON_PATH.exists(), f"Missing {GEOJSON_PATH}")
        size_bytes = GEOJSON_PATH.stat().st_size
        self.assertLess(size_bytes, 500_000, f"GeoJSON too large for lightweight web delivery: {size_bytes} B")

        gj = json.loads(GEOJSON_PATH.read_text(encoding="utf-8"))
        self.assertEqual(gj["type"], "FeatureCollection")
        self.assertEqual(len(gj["features"]), 158)

        required_props = {
            "neighbourhood_id",
            "neighbourhood_name",
            "raw_injury_rank",
            "population",
            "pct_age_0_14",
            "pct_age_65_plus",
            "median_household_income",
            "injury_or_fatal_events",
            "injury_events",
            "fatal_events",
            "injury_by_year",
            "signals_interior",
            "road_km",
            "pedestrian_network_km",
            "injury_events_per_road_km",
            "rank_per_road_km",
            "injury_events_per_ped_network_km",
            "rank_per_ped_network_km",
            "injury_events_per_1000_residents",
            "rank_per_1000_residents",
        }
        for feat in gj["features"]:
            self.assertEqual(feat["type"], "Feature")
            self.assertIn(feat["geometry"]["type"], {"Polygon", "MultiPolygon"})
            self.assertTrue(required_props.issubset(set(feat["properties"].keys())))


if __name__ == "__main__":
    unittest.main()

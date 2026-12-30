"""Static audit tests for the modular PostgreSQL/PostGIS SQL pipeline."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = REPO_ROOT / "sql"


class TestSQLPipelineAudit(unittest.TestCase):
    def test_expected_sql_stages_exist(self) -> None:
        expected_files = [
            "01_schema/00_extensions_and_schemas.sql",
            "01_schema/01_core_tables.sql",
            "02_staging/01_staging_tables.sql",
            "03_core/01_load_neighbourhoods_and_profiles.sql",
            "03_core/02_load_road_and_pedestrian_network.sql",
            "03_core/03_load_traffic_collisions.sql",
            "03_core/04_indexes_and_analyze.sql",
            "04_analytics/01_views.sql",
            "04_analytics/02_temporal_trends.sql",
            "04_analytics/03_spatial_context.sql",
            "04_analytics/04_neighbourhood_rankings.sql",
            "05_validation/01_data_quality_checks.sql",
            "06_performance/01_explain_analyze.sql",
            "07_exports/01_export_views.sql",
        ]
        for rel in expected_files:
            self.assertTrue((SQL_DIR / rel).exists(), f"Missing SQL stage: {rel}")

    def test_analytics_views_have_zero_raw_schema_leakage(self) -> None:
        for sql_file in (SQL_DIR / "04_analytics").glob("*.sql"):
            content = sql_file.read_text(encoding="utf-8")
            # Strip single-line SQL comments before scanning for raw. references
            code_only = re.sub(r"--.*", "", content)
            self.assertNotRegex(
                code_only,
                r"\braw\.",
                f"Analytics script {sql_file.name} should not query raw.* directly",
            )

    def test_neighbourhoods_gist_index_built_before_signal_load(self) -> None:
        stage_01 = (SQL_DIR / "03_core" / "01_load_neighbourhoods_and_profiles.sql").read_text(encoding="utf-8")
        self.assertIn("USING GIST (geom)", stage_01)

    def test_core_tables_use_typed_timestamps_and_explicit_geometries(self) -> None:
        ddl = (SQL_DIR / "01_schema" / "01_core_tables.sql").read_text(encoding="utf-8")
        self.assertIn("TIMESTAMP WITHOUT TIME ZONE", ddl)
        self.assertIn("geometry(MultiPolygon, 26917)", ddl)
        self.assertIn("geometry(MultiLineString, 26917)", ddl)
        self.assertIn("geometry(Point, 26917)", ddl)
        self.assertNotIn("geometry(Geometry,", ddl)
        self.assertIn("core.road_feature_classes", ddl)
        self.assertIn("GENERATED ALWAYS AS", ddl)

    def test_no_unix_shell_escapes_in_core_sql(self) -> None:
        for stage in ("01_schema", "02_staging", "03_core", "04_analytics", "05_validation", "07_exports"):
            for sql_file in (SQL_DIR / stage).glob("*.sql"):
                text = sql_file.read_text(encoding="utf-8")
                self.assertNotRegex(text, r"(?m)^\\!", f"Found psql shell escape in {sql_file}")


if __name__ == "__main__":
    unittest.main()

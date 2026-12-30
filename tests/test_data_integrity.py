"""Tests verifying numerical integrity and cross-file reconciliation of processed exports."""

from __future__ import annotations

import csv
import json
import unittest
from pathlib import Path

from toronto_road_safety.validators import validate_processed_exports

REPO_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = REPO_ROOT / "data" / "processed"


class TestDataIntegrity(unittest.TestCase):
    def test_all_validator_checks_pass(self) -> None:
        findings = validate_processed_exports(PROCESSED_DIR)
        self.assertGreaterEqual(len(findings), 12)
        failures = [f"{f.name}: {f.detail}" for f in findings if not f.passed]
        self.assertEqual(failures, [], f"Data validation failures: {failures}")

    def test_authoritative_headline_totals(self) -> None:
        overview = json.loads((PROCESSED_DIR / "json" / "overview.json").read_text(encoding="utf-8"))
        kpis = overview["kpis"]
        self.assertEqual(kpis["all_pedestrian_events"], 6020)
        self.assertEqual(kpis["injury_or_fatal_events"], 4416)
        self.assertEqual(kpis["injury_events"], 4323)
        self.assertEqual(kpis["fatal_events"], 94)
        self.assertEqual(kpis["both_injury_and_fatal_events"], 1)
        self.assertEqual(kpis["unassigned_nsa_events"], 242)
        self.assertEqual(kpis["linked_injury_or_fatal_events"], 4174)
        self.assertEqual(kpis["linked_injury_events"], 4086)
        self.assertEqual(kpis["linked_fatal_events"], 89)
        self.assertAlmostEqual(kpis["fatal_share_of_all_pct"], 1.56, places=2)
        self.assertAlmostEqual(kpis["fatal_share_of_injury_or_fatal_pct"], 2.13, places=2)

    def test_annual_series_matches_verified_counts(self) -> None:
        with (PROCESSED_DIR / "csv" / "annual_summary.csv").open("r", encoding="utf-8") as fh:
            rows = {int(r["collision_year"]): r for r in csv.DictReader(fh)}

        expected = {
            2022: (1271, 942, 922, 21, 69),
            2023: (1522, 1153, 1124, 29, 58),
            2024: (1632, 1196, 1173, 23, 60),
            2025: (1595, 1125, 1104, 21, 55),
        }
        for yr, (all_ev, inj_fat, inj, fat, unass) in expected.items():
            row = rows[yr]
            self.assertEqual(int(row["all_pedestrian_events"]), all_ev)
            self.assertEqual(int(row["injury_or_fatal_events"]), inj_fat)
            self.assertEqual(int(row["injury_events"]), inj)
            self.assertEqual(int(row["fatal_events"]), fat)
            self.assertEqual(int(row["unassigned_events"]), unass)

    def test_top_neighbourhood_and_normalized_leader(self) -> None:
        hoods = json.loads((PROCESSED_DIR / "json" / "neighbourhoods.json").read_text(encoding="utf-8"))
        by_id = {h["neighbourhood_id"]: h for h in hoods}

        wexford = by_id["119"]
        self.assertEqual(wexford["neighbourhood_name"], "Wexford/Maryvale")
        self.assertEqual(wexford["raw_injury_rank"], 1)
        self.assertEqual(wexford["injury_events"], 92)
        self.assertEqual(wexford["fatal_events"], 3)
        self.assertEqual(wexford["rank_per_road_km"], 40)
        self.assertEqual(wexford["rank_per_ped_network_km"], 37)
        self.assertEqual(wexford["rank_per_1000_residents"], 5)

        yonge_bay = by_id["170"]
        self.assertEqual(yonge_bay["neighbourhood_name"], "Yonge-Bay Corridor")
        self.assertEqual(yonge_bay["raw_injury_rank"], 6)
        self.assertEqual(yonge_bay["rank_per_road_km"], 1)
        self.assertEqual(yonge_bay["rank_per_ped_network_km"], 1)
        self.assertEqual(yonge_bay["rank_per_1000_residents"], 1)
        self.assertAlmostEqual(yonge_bay["injury_events_per_road_km"], 3.827, places=3)
        self.assertAlmostEqual(yonge_bay["injury_events_per_ped_network_km"], 2.265, places=3)
        self.assertAlmostEqual(yonge_bay["injury_events_per_1000_residents"], 5.299, places=3)

    def test_traffic_volume_csv_has_no_raw_wkb_hex(self) -> None:
        with (PROCESSED_DIR / "csv" / "traffic_volume_coverage.csv").open("r", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            self.assertNotIn("geom", reader.fieldnames or [])
            rows = list(reader)
        self.assertEqual(len(rows), 27)
        self.assertEqual(sum(int(r["observations"]) for r in rows), 17568)


if __name__ == "__main__":
    unittest.main()

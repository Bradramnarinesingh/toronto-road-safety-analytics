"""Automated data-quality validation suite for processed CSV, JSON, and GeoJSON exports."""

from __future__ import annotations

import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ValidationFinding:
    name: str
    passed: bool
    detail: str


def _iter_coords(obj: Any):
    if isinstance(obj, list):
        if obj and isinstance(obj[0], (int, float)):
            yield (obj[0], obj[1])
        else:
            for item in obj:
                yield from _iter_coords(item)


def validate_processed_exports(processed_dir: Path) -> list[ValidationFinding]:
    """Run deterministic integrity, schema, geospatial, and payload-budget checks."""
    findings: list[ValidationFinding] = []
    json_dir = processed_dir / "json"
    csv_dir = processed_dir / "csv"
    geojson_path = processed_dir / "geojson" / "toronto_neighbourhoods.geojson"

    overview = json.loads((json_dir / "overview.json").read_text(encoding="utf-8"))
    trends = json.loads((json_dir / "trends.json").read_text(encoding="utf-8"))
    hoods = json.loads((json_dir / "neighbourhoods.json").read_text(encoding="utf-8"))
    comparison = json.loads((json_dir / "comparison.json").read_text(encoding="utf-8"))
    quality = json.loads((json_dir / "quality_audit.json").read_text(encoding="utf-8"))
    geojson = json.loads(geojson_path.read_text(encoding="utf-8"))

    kpis = overview["kpis"]

    # 1. Headline KPI invariants
    findings.append(
        ValidationFinding(
            "kpi_all_pedestrian_events",
            kpis["all_pedestrian_events"] == 6020,
            f"observed={kpis['all_pedestrian_events']}, expected=6020",
        )
    )
    findings.append(
        ValidationFinding(
            "kpi_injury_or_fatal_reconciliation",
            (
                kpis["injury_events"]
                + kpis["fatal_events"]
                - kpis["both_injury_and_fatal_events"]
                == kpis["injury_or_fatal_events"]
                == 4416
            ),
            f"{kpis['injury_events']} + {kpis['fatal_events']} - {kpis['both_injury_and_fatal_events']} = {kpis['injury_or_fatal_events']}",
        )
    )
    findings.append(
        ValidationFinding(
            "kpi_linked_plus_unassigned",
            kpis["linked_injury_or_fatal_events"] + kpis["unassigned_nsa_events"] == 4416,
            f"{kpis['linked_injury_or_fatal_events']} + {kpis['unassigned_nsa_events']} = {kpis['linked_injury_or_fatal_events'] + kpis['unassigned_nsa_events']}",
        )
    )

    # 2. Temporal trend reconciliation
    annual_sum = sum(r["injury_or_fatal_events"] for r in trends["annual"])
    monthly_sum = sum(r["injury_or_fatal_events"] for r in trends["monthly"])
    dow_sum = sum(r["injury_or_fatal_events"] for r in trends["day_of_week"])
    hourly_sum = sum(r["injury_or_fatal_events"] for r in trends["hourly"])
    findings.append(
        ValidationFinding(
            "temporal_sums_match_4416",
            annual_sum == monthly_sum == dow_sum == hourly_sum == 4416,
            f"annual={annual_sum}, monthly={monthly_sum}, dow={dow_sum}, hourly={hourly_sum}",
        )
    )

    # 3. Neighbourhood completeness & CSV/JSON parity
    hood_ids = {h["neighbourhood_id"] for h in hoods}
    findings.append(
        ValidationFinding(
            "neighbourhood_count_158_unique",
            len(hoods) == 158 and len(hood_ids) == 158,
            f"rows={len(hoods)}, unique_ids={len(hood_ids)}",
        )
    )

    with (csv_dir / "neighbourhood_metrics.csv").open("r", encoding="utf-8", newline="") as fh:
        csv_hoods = list(csv.DictReader(fh))
    findings.append(
        ValidationFinding(
            "csv_json_neighbourhood_parity",
            len(csv_hoods) == 158
            and sum(int(r["injury_events"]) for r in csv_hoods) == 4086
            and sum(int(r["fatal_events"]) for r in csv_hoods) == 89,
            f"csv_rows={len(csv_hoods)}, sum_injury={sum(int(r['injury_events']) for r in csv_hoods)}, sum_fatal={sum(int(r['fatal_events']) for r in csv_hoods)}",
        )
    )

    # Check per-neighbourhood annual sum == total injury_events
    year_mismatch = [
        h["neighbourhood_id"]
        for h in hoods
        if sum(h["injury_by_year"].values()) != h["injury_events"]
    ]
    findings.append(
        ValidationFinding(
            "neighbourhood_yearly_breakdown_reconciles",
            len(year_mismatch) == 0,
            f"mismatches={len(year_mismatch)}",
        )
    )

    # Check finite numeric values across all neighbourhoods
    numeric_keys = [
        "population",
        "pct_age_0_14",
        "pct_age_65_plus",
        "median_household_income",
        "road_km",
        "pedestrian_network_km",
        "injury_events_per_road_km",
        "injury_events_per_ped_network_km",
        "injury_events_per_1000_residents",
    ]
    bad_nums = []
    for h in hoods:
        for key in numeric_keys:
            val = h.get(key)
            if not isinstance(val, (int, float)) or not math.isfinite(val) or val < 0:
                bad_nums.append((h["neighbourhood_id"], key, val))
    findings.append(
        ValidationFinding(
            "neighbourhood_metrics_finite_nonnegative",
            len(bad_nums) == 0,
            f"invalid_values={len(bad_nums)}",
        )
    )

    # 4. Comparison & QA consistency
    q5_groups = {g["report_group"]: g for g in comparison["top_10_vs_other_148"]}
    findings.append(
        ValidationFinding(
            "top10_vs_rest_totals",
            q5_groups["Top 10"]["neighbourhoods"] == 10
            and q5_groups["Other neighbourhoods"]["neighbourhoods"] == 148
            and q5_groups["Top 10"]["injury_events"] + q5_groups["Other neighbourhoods"]["injury_events"] == 4086,
            f"top10={q5_groups['Top 10']['injury_events']}, other={q5_groups['Other neighbourhoods']['injury_events']}",
        )
    )

    s1_sum = sum(r["events"] for r in quality["spatial_point_coverage_s1"])
    findings.append(
        ValidationFinding(
            "spatial_qa_s1_sum_4416",
            s1_sum == 4416,
            f"s1_sum={s1_sum}",
        )
    )

    # 5. GeoJSON RFC 7946 structural, Toronto WGS84 bounds, and payload budget check
    gj_features = geojson.get("features", [])
    gj_ids = {f["properties"]["neighbourhood_id"] for f in gj_features}
    out_of_bounds = 0
    for feat in gj_features:
        for lon, lat in _iter_coords(feat["geometry"]["coordinates"]):
            if not (-80.0 <= lon <= -79.0 and 43.4 <= lat <= 44.0):
                out_of_bounds += 1

    gj_bytes = geojson_path.stat().st_size
    findings.append(
        ValidationFinding(
            "geojson_158_features_matching_ids",
            geojson.get("type") == "FeatureCollection" and len(gj_features) == 158 and gj_ids == hood_ids,
            f"features={len(gj_features)}, ids_match={gj_ids == hood_ids}",
        )
    )
    findings.append(
        ValidationFinding(
            "geojson_toronto_wgs84_bounds",
            out_of_bounds == 0,
            f"out_of_bounds_vertices={out_of_bounds}",
        )
    )
    findings.append(
        ValidationFinding(
            "geojson_web_payload_under_500kb",
            gj_bytes < 500_000,
            f"bytes={gj_bytes} ({gj_bytes / 1024:.1f} KB)",
        )
    )

    return findings

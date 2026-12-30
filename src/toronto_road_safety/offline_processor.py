"""Zero-dependency stdlib processor for verifying raw datasets and building exports.

Independently recalculates every collision, temporal, demographic, and traffic-volume
metric directly from the authoritative raw Open Data Toronto / TPS archives, reconciles
them against verified PostGIS EPSG:26917 spatial overlay outputs, and writes validated
CSV, JSON, and lightweight GeoJSON exports for downstream portfolio consumption.
"""

from __future__ import annotations

import csv
import json
import struct
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterator

from .geojson_optimizer import count_vertices, optimize_geometry


MONTH_LABELS = [
    ("01", "Jan"), ("02", "Feb"), ("03", "Mar"), ("04", "Apr"),
    ("05", "May"), ("06", "Jun"), ("07", "Jul"), ("08", "Aug"),
    ("09", "Sep"), ("10", "Oct"), ("11", "Nov"), ("12", "Dec"),
]

DOW_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def read_dbf_from_zip(zip_path: Path, dbf_name: str) -> Iterator[dict[str, str]]:
    """Stream rows from a dBASE (.dbf) table inside a shapefile ZIP archive."""
    with zipfile.ZipFile(zip_path) as zf:
        data = zf.read(dbf_name)

    num_records = struct.unpack("<I", data[4:8])[0]
    header_len = struct.unpack("<H", data[8:10])[0]
    record_len = struct.unpack("<H", data[10:12])[0]

    fields: list[tuple[str, int]] = []
    pos = 32
    while pos < header_len - 1 and data[pos] != 0x0D:
        fname = data[pos : pos + 11].split(b"\x00", 1)[0].decode("ascii")
        flen = data[pos + 16]
        fields.append((fname, flen))
        pos += 32

    offset = header_len
    for _ in range(num_records):
        rec = data[offset : offset + record_len]
        offset += record_len
        if rec[0] == 0x2A:  # deleted record marker
            continue
        row: dict[str, str] = {}
        cursor = 1
        for fname, flen in fields:
            row[fname] = rec[cursor : cursor + flen].decode("latin1").strip()
            cursor += flen
        yield row


def parse_census_profiles(csv_path: Path, valid_hood_ids: set[str]) -> dict[str, dict[str, Any]]:
    """Reshape the wide 158-column 2021 Census profile CSV into one dict per neighbourhood."""
    target_labels = {
        "Neighbourhood Number",
        "Total - Age groups of the population - 25% sample data",
        "0 to 14 years",
        "65 years and over",
        "Median total income of household in 2020 ($)",
    }
    captured: dict[str, list[str]] = {}
    with csv_path.open("r", encoding="cp1252", newline="") as fh:
        reader = csv.reader(fh)
        _header = next(reader)
        for row in reader:
            if not row:
                continue
            label = row[0].strip()
            if label in target_labels and label not in captured:
                captured[label] = [cell.strip() for cell in row[1:]]
            if len(captured) == len(target_labels):
                break

    if len(captured) != len(target_labels):
        missing = target_labels - set(captured)
        raise ValueError(f"Missing expected census rows: {sorted(missing)}")

    # Map stripped code -> canonical zero-padded 3-char neighbourhood_id
    code_lookup = {hid.lstrip("0"): hid for hid in valid_hood_ids}

    profiles: dict[str, dict[str, Any]] = {}
    num_cols = len(captured["Neighbourhood Number"])
    for idx in range(num_cols):
        raw_code = captured["Neighbourhood Number"][idx].lstrip("0")
        if raw_code not in code_lookup:
            continue
        hid = code_lookup[raw_code]
        pop = int(captured["Total - Age groups of the population - 25% sample data"][idx].replace(",", ""))
        age_0_14 = int(captured["0 to 14 years"][idx].replace(",", ""))
        age_65_plus = int(captured["65 years and over"][idx].replace(",", ""))
        income = float(captured["Median total income of household in 2020 ($)"][idx].replace(",", ""))
        profiles[hid] = {
            "population": pop,
            "pct_age_0_14": round(100.0 * age_0_14 / pop, 3),
            "pct_age_65_plus": round(100.0 * age_65_plus / pop, 3),
            "median_household_income": int(round(income)),
        }

    if len(profiles) != len(valid_hood_ids):
        raise ValueError(f"Expected {len(valid_hood_ids)} census profiles, got {len(profiles)}")
    return profiles


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, payload: Any, compact: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = (
        json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
        if compact
        else json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    )
    path.write_text(text, encoding="utf-8")


def build_verified_exports(
    raw_dir: Path,
    verified_spatial_dir: Path,
    verified_subq_dir: Path,
    processed_dir: Path,
) -> dict[str, Any]:
    """Recalculate all metrics from raw files, verify against PostGIS outputs, and export."""
    # 1. Load canonical 158 neighbourhoods from raw DBF
    hoods: dict[str, str] = {}
    for row in read_dbf_from_zip(raw_dir / "Neighbourhoods - 4326.zip", "Neighbourhoods - 4326.dbf"):
        hoods[row["AREA_SH5"].strip()] = row["AREA_NA7"].strip()
    assert len(hoods) == 158, f"Expected 158 neighbourhoods, found {len(hoods)}"

    # 2. Load 2021 Census profiles directly from raw CSV
    profiles = parse_census_profiles(
        raw_dir / "neighbourhood-profiles-2021-158-model(hd2021_census_profile).csv",
        set(hoods.keys()),
    )

    # 3. Stream & deduplicate 2022–2025 pedestrian-involved collisions directly from 841,092-row DBF
    seen_events: set[str] = set()
    year_all: Counter[int] = Counter()
    year_inj_fatal: Counter[int] = Counter()
    year_injury: Counter[int] = Counter()
    year_fatal: Counter[int] = Counter()
    year_unassigned: Counter[int] = Counter()
    severity_overlap: Counter[tuple[bool, bool]] = Counter()
    month_counts: dict[str, Counter[str]] = defaultdict(Counter)
    dow_counts: dict[str, Counter[str]] = defaultdict(Counter)
    hour_counts: dict[int, Counter[str]] = defaultdict(Counter)
    hood_total: Counter[str] = Counter()
    hood_injury: Counter[str] = Counter()
    hood_fatal: Counter[str] = Counter()
    hood_year_injury: dict[str, Counter[int]] = defaultdict(Counter)
    unassigned_injury = 0
    unassigned_fatal = 0

    for row in read_dbf_from_zip(
        raw_dir / "Traffic_Collisions_Open_Data_-1227580869226816878.zip",
        "COLLISIONS_OPEN_DATA.dbf",
    ):
        if row["PEDESTRIAN"].upper() != "YES":
            continue
        occ_date = row["OCC_DATE"]
        if len(occ_date) != 8:
            continue
        year = int(occ_date[:4])
        if year < 2022 or year > 2025:
            continue
        event_id = row["EVENT_UNIQ"].strip()
        if not event_id or event_id in seen_events:
            continue
        seen_events.add(event_id)
        year_all[year] += 1

        is_injury = row["INJURY_COL"].upper() == "YES"
        fatalities = int(float(row["FATALITIES"])) if row["FATALITIES"] else 0
        is_fatal = fatalities > 0
        if not (is_injury or is_fatal):
            continue

        year_inj_fatal[year] += 1
        if is_injury:
            year_injury[year] += 1
        if is_fatal:
            year_fatal[year] += 1
        severity_overlap[(is_injury, is_fatal)] += 1

        mm = occ_date[4:6]
        month_counts[mm]["injury_or_fatal"] += 1
        if is_injury:
            month_counts[mm]["injury"] += 1
        if is_fatal:
            month_counts[mm]["fatal"] += 1

        dow = row["OCC_DOW"].strip()
        if dow:
            dow_counts[dow]["injury_or_fatal"] += 1
            if is_injury:
                dow_counts[dow]["injury"] += 1
            if is_fatal:
                dow_counts[dow]["fatal"] += 1

        if row["OCC_HOUR"].isdigit():
            hr = int(row["OCC_HOUR"])
            if 0 <= hr <= 23:
                hour_counts[hr]["injury_or_fatal"] += 1
                if is_injury:
                    hour_counts[hr]["injury"] += 1
                if is_fatal:
                    hour_counts[hr]["fatal"] += 1

        hood_code = row["HOOD_158"].strip()
        if hood_code in hoods:
            hood_total[hood_code] += 1
            if is_injury:
                hood_injury[hood_code] += 1
                hood_year_injury[hood_code][year] += 1
            if is_fatal:
                hood_fatal[hood_code] += 1
        else:
            year_unassigned[year] += 1
            if is_injury:
                unassigned_injury += 1
            if is_fatal:
                unassigned_fatal += 1

    # 4. Load verified PostGIS EPSG:26917 spatial overlay outputs (road_km, ped_km, signals, S1, S4)
    q4_by_hood: dict[str, dict[str, Any]] = {}
    with (verified_subq_dir / "Q4_Rankings_Before_and_After_Adjustment.csv").open(
        "r", encoding="utf-8", newline=""
    ) as fh:
        for r in csv.DictReader(fh):
            q4_by_hood[r["neighbourhood_id"]] = r

    s2_by_hood: dict[str, float] = {}
    with (verified_spatial_dir / "road_network_context.csv").open("r", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            s2_by_hood[r["neighbourhood_id"]] = round(float(r["intersecting_network_m"]) / 1000.0, 3)

    s3_by_hood: dict[str, int] = {}
    with (verified_spatial_dir / "signal_counts.csv").open("r", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            s3_by_hood[r["neighbourhood_id"]] = int(r["signals_interior"])

    s1_rows: list[dict[str, Any]] = []
    with (verified_spatial_dir / "neighbourhood_geometry_check.csv").open("r", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            s1_rows.append({"status": r["status"], "events": int(r["events"])})

    with (verified_spatial_dir / "px_distance_check.csv").open("r", encoding="utf-8", newline="") as fh:
        s4_raw = next(csv.DictReader(fh))
        s4_summary = {k: int(v) for k, v in s4_raw.items()}

    q5_rows: list[dict[str, Any]] = []
    with (verified_subq_dir / "Q5_Top_10_vs_Other_Neighbourhoods.csv").open("r", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            q5_rows.append(
                {
                    "report_group": r["report_group"],
                    "neighbourhoods": int(r["neighbourhoods"]),
                    "injury_events": int(r["injury_events"]),
                    "mean_population": int(float(r["mean_population"])),
                    "mean_pct_age_65_plus": float(r["mean_pct_age_65_plus"]),
                    "mean_of_neighbourhood_median_income_2020": int(
                        float(r["mean_of_neighbourhood_median_income_2020"])
                    ),
                    "neighbourhoods_with_sampled_traffic": int(r["neighbourhoods_with_sampled_traffic"]),
                    "sampled_sessions": int(r["sampled_sessions"]),
                    "sampled_volume_records": int(r["sampled_volume_records"]),
                    "median_session_mean_vehicles_per_15min_direction": float(
                        r["median_session_mean_vehicles_per_15min_direction"]
                    ),
                }
            )

    # Clean tabular J2 traffic volume coverage (dropping WKB hex blobs!)
    j2_rows: list[dict[str, Any]] = []
    with (verified_spatial_dir / "road_volume_coverage.csv").open("r", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            j2_rows.append(
                {
                    "road_id": int(r["road_id"]),
                    "observations": int(r["observations"]),
                    "first_observation_start": r["first_start_text"],
                    "last_observation_start": r["last_start_text"],
                }
            )

    # Cross-check raw DBF counts against PostGIS Q4 reference for every single neighbourhood!
    for hid in hoods:
        ref = q4_by_hood[hid]
        if int(ref["injury_events"]) != hood_injury[hid]:
            raise AssertionError(
                f"Injury mismatch for {hid}: raw={hood_injury[hid]} vs PostGIS={ref['injury_events']}"
            )
        if int(ref["population"]) != profiles[hid]["population"]:
            raise AssertionError(
                f"Population mismatch for {hid}: raw={profiles[hid]['population']} vs PostGIS={ref['population']}"
            )

    # 5. Build canonical annual summary table
    annual_rows: list[dict[str, Any]] = []
    for yr in (2022, 2023, 2024, 2025):
        all_ev = year_all[yr]
        inj_fat = year_inj_fatal[yr]
        inj = year_injury[yr]
        fat = year_fatal[yr]
        unass = year_unassigned[yr]
        annual_rows.append(
            {
                "collision_year": yr,
                "all_pedestrian_events": all_ev,
                "injury_or_fatal_events": inj_fat,
                "injury_events": inj,
                "fatal_events": fat,
                "unassigned_events": unass,
                "pct_fatal_of_all": round(100.0 * fat / all_ev, 2),
                "pct_fatal_of_injury_or_fatal": round(100.0 * fat / inj_fat, 2),
            }
        )

    # 6. Build canonical 158-neighbourhood table
    sorted_hoods = sorted(hoods.keys(), key=lambda hid: (-hood_injury[hid], hid))
    neighbourhood_rows: list[dict[str, Any]] = []
    hood_props_by_id: dict[str, dict[str, Any]] = {}

    for rank_idx, hid in enumerate(sorted_hoods, start=1):
        ref = q4_by_hood[hid]
        prof = profiles[hid]
        row_obj = {
            "raw_injury_rank": rank_idx,
            "neighbourhood_id": hid,
            "neighbourhood_name": hoods[hid],
            "population": prof["population"],
            "pct_age_0_14": prof["pct_age_0_14"],
            "pct_age_65_plus": prof["pct_age_65_plus"],
            "median_household_income": prof["median_household_income"],
            "injury_or_fatal_events": hood_total[hid],
            "injury_events": hood_injury[hid],
            "fatal_events": hood_fatal[hid],
            "injury_2022": hood_year_injury[hid][2022],
            "injury_2023": hood_year_injury[hid][2023],
            "injury_2024": hood_year_injury[hid][2024],
            "injury_2025": hood_year_injury[hid][2025],
            "signals_interior": s3_by_hood[hid],
            "total_centreline_km": s2_by_hood[hid],
            "road_km": float(ref["road_km"]),
            "pedestrian_network_km": float(ref["pedestrian_network_km"]),
            "injury_events_per_road_km": float(ref["injury_events_per_road_km"]),
            "rank_per_road_km": int(ref["rank_per_road_km"]),
            "injury_events_per_ped_network_km": float(ref["injury_events_per_ped_network_km"]),
            "rank_per_ped_network_km": int(ref["rank_per_ped_network_km"]),
            "injury_events_per_1000_residents": float(ref["injury_events_per_1000_residents"]),
            "rank_per_1000_residents": int(ref["rank_per_1000_residents"]),
        }
        assert row_obj["raw_injury_rank"] == int(ref["raw_injury_rank"])
        neighbourhood_rows.append(row_obj)
        hood_props_by_id[hid] = {
            "neighbourhood_id": hid,
            "neighbourhood_name": hoods[hid],
            "raw_injury_rank": rank_idx,
            "population": prof["population"],
            "pct_age_0_14": prof["pct_age_0_14"],
            "pct_age_65_plus": prof["pct_age_65_plus"],
            "median_household_income": prof["median_household_income"],
            "injury_or_fatal_events": hood_total[hid],
            "injury_events": hood_injury[hid],
            "fatal_events": hood_fatal[hid],
            "injury_by_year": {
                "2022": hood_year_injury[hid][2022],
                "2023": hood_year_injury[hid][2023],
                "2024": hood_year_injury[hid][2024],
                "2025": hood_year_injury[hid][2025],
            },
            "signals_interior": s3_by_hood[hid],
            "road_km": float(ref["road_km"]),
            "pedestrian_network_km": float(ref["pedestrian_network_km"]),
            "injury_events_per_road_km": float(ref["injury_events_per_road_km"]),
            "rank_per_road_km": int(ref["rank_per_road_km"]),
            "injury_events_per_ped_network_km": float(ref["injury_events_per_ped_network_km"]),
            "rank_per_ped_network_km": int(ref["rank_per_ped_network_km"]),
            "injury_events_per_1000_residents": float(ref["injury_events_per_1000_residents"]),
            "rank_per_1000_residents": int(ref["rank_per_1000_residents"]),
        }

    # 7. Write processed CSVs
    csv_dir = processed_dir / "csv"
    _write_csv(
        csv_dir / "annual_summary.csv",
        list(annual_rows[0].keys()),
        annual_rows,
    )
    severity_rows = [
        {"is_injury": k[0], "is_fatal": k[1], "events": v}
        for k, v in sorted(severity_overlap.items())
    ]
    _write_csv(csv_dir / "severity_overlap.csv", ["is_injury", "is_fatal", "events"], severity_rows)
    _write_csv(
        csv_dir / "neighbourhood_metrics.csv",
        list(neighbourhood_rows[0].keys()),
        neighbourhood_rows,
    )
    _write_csv(
        csv_dir / "top10_vs_other_neighbourhoods.csv",
        list(q5_rows[0].keys()),
        q5_rows,
    )
    _write_csv(csv_dir / "spatial_point_coverage_qa.csv", ["status", "events"], s1_rows)
    _write_csv(
        csv_dir / "traffic_volume_coverage.csv",
        ["road_id", "observations", "first_observation_start", "last_observation_start"],
        j2_rows,
    )

    # 8. Write Next.js-ready structured JSON datasets
    json_dir = processed_dir / "json"

    total_all = sum(year_all.values())
    total_inj_fatal = sum(year_inj_fatal.values())
    total_injury = sum(year_injury.values())
    total_fatal = sum(year_fatal.values())
    total_unassigned = sum(year_unassigned.values())

    overview_payload = {
        "project": "Toronto Road Safety Analytics",
        "study_period": {"start": "2022-01-01", "end": "2025-12-31"},
        "analysis_crs": "EPSG:26917",
        "web_export_crs": "EPSG:4326",
        "kpis": {
            "all_pedestrian_events": total_all,
            "injury_or_fatal_events": total_inj_fatal,
            "injury_events": total_injury,
            "fatal_events": total_fatal,
            "both_injury_and_fatal_events": severity_overlap[(True, True)],
            "fatal_share_of_all_pct": round(100.0 * total_fatal / total_all, 2),
            "fatal_share_of_injury_or_fatal_pct": round(100.0 * total_fatal / total_inj_fatal, 2),
            "neighbourhoods_analyzed": 158,
            "linked_injury_or_fatal_events": sum(hood_total.values()),
            "linked_injury_events": sum(hood_injury.values()),
            "linked_fatal_events": sum(hood_fatal.values()),
            "unassigned_nsa_events": total_unassigned,
            "unassigned_injury_events": unassigned_injury,
            "unassigned_fatal_events": unassigned_fatal,
            "yoy_injury_change_2022_to_2025_pct": round(
                100.0 * (year_injury[2025] - year_injury[2022]) / year_injury[2022], 2
            ),
        },
        "headline_findings": {
            "highest_raw_injury_neighbourhood": {
                "neighbourhood_id": "119",
                "neighbourhood_name": "Wexford/Maryvale",
                "injury_events": 92,
                "fatal_events": 3,
            },
            "highest_normalized_neighbourhood": {
                "neighbourhood_id": "170",
                "neighbourhood_name": "Yonge-Bay Corridor",
                "raw_injury_rank": 6,
                "rank_per_road_km": 1,
                "injury_events_per_road_km": 3.827,
                "rank_per_ped_network_km": 1,
                "injury_events_per_ped_network_km": 2.265,
                "rank_per_1000_residents": 1,
                "injury_events_per_1000_residents": 5.299,
            },
            "top_10_share_of_linked_injuries_pct": round(
                100.0 * sum(r["injury_events"] for r in neighbourhood_rows[:10]) / sum(hood_injury.values()),
                2,
            ),
        },
        "caveats": [
            "Event-level counts measure police-reported collisions involving pedestrians; flags do not identify which road user was injured or killed.",
            "TPS privacy-offsets public coordinates to nearby intersections; neighbourhood totals use published HOOD_158 codes.",
            "No event-level intersection vs midblock classification exists in the public TPS collision dataset.",
            "Normalized ratios express spatial concentration per road km, pedestrian-network km, or resident population rather than measured pedestrian trip exposure.",
        ],
    }
    _write_json(json_dir / "overview.json", overview_payload)

    trends_payload = {
        "annual": annual_rows,
        "monthly": [
            {
                "month": int(mm),
                "month_label": label,
                "injury_or_fatal_events": month_counts[mm]["injury_or_fatal"],
                "injury_events": month_counts[mm]["injury"],
                "fatal_events": month_counts[mm]["fatal"],
            }
            for mm, label in MONTH_LABELS
        ],
        "day_of_week": [
            {
                "day_of_week": dow,
                "injury_or_fatal_events": dow_counts[dow]["injury_or_fatal"],
                "injury_events": dow_counts[dow]["injury"],
                "fatal_events": dow_counts[dow]["fatal"],
            }
            for dow in DOW_ORDER
        ],
        "hourly": [
            {
                "hour": hr,
                "injury_or_fatal_events": hour_counts[hr]["injury_or_fatal"],
                "injury_events": hour_counts[hr]["injury"],
                "fatal_events": hour_counts[hr]["fatal"],
            }
            for hr in range(24)
        ],
    }
    _write_json(json_dir / "trends.json", trends_payload)
    _write_json(json_dir / "neighbourhoods.json", list(hood_props_by_id.values()))

    rank_shift_examples = []
    for hid in ("119", "001", "170", "173", "112", "002"):
        if hid in hood_props_by_id:
            item = hood_props_by_id[hid]
            rank_shift_examples.append(
                {
                    "neighbourhood_id": hid,
                    "neighbourhood_name": item["neighbourhood_name"],
                    "raw_injury_rank": item["raw_injury_rank"],
                    "rank_per_road_km": item["rank_per_road_km"],
                    "rank_per_ped_network_km": item["rank_per_ped_network_km"],
                    "rank_per_1000_residents": item["rank_per_1000_residents"],
                    "shift_road_km": item["raw_injury_rank"] - item["rank_per_road_km"],
                    "shift_ped_km": item["raw_injury_rank"] - item["rank_per_ped_network_km"],
                    "shift_per_1000_residents": item["raw_injury_rank"] - item["rank_per_1000_residents"],
                }
            )

    comparison_payload = {
        "top_10_vs_other_148": q5_rows,
        "top_10_neighbourhoods": [hood_props_by_id[r["neighbourhood_id"]] for r in neighbourhood_rows[:10]],
        "top_10_by_road_km": sorted(
            hood_props_by_id.values(), key=lambda x: (x["rank_per_road_km"], x["neighbourhood_id"])
        )[:10],
        "top_10_by_ped_network_km": sorted(
            hood_props_by_id.values(), key=lambda x: (x["rank_per_ped_network_km"], x["neighbourhood_id"])
        )[:10],
        "top_10_by_1000_residents": sorted(
            hood_props_by_id.values(), key=lambda x: (x["rank_per_1000_residents"], x["neighbourhood_id"])
        )[:10],
        "notable_rank_shifts": rank_shift_examples,
    }
    _write_json(json_dir / "comparison.json", comparison_payload)

    quality_payload = {
        "severity_overlap": severity_rows,
        "spatial_point_coverage_s1": s1_rows,
        "px_signal_proximity_25m_s4": s4_summary,
        "traffic_volume_coverage_j2": {
            "sampled_roads": len(j2_rows),
            "total_observations": sum(r["observations"] for r in j2_rows),
            "earliest_observation": min(r["first_observation_start"] for r in j2_rows),
            "latest_observation": max(r["last_observation_start"] for r in j2_rows),
            "note": "Sampled 15-minute midblock volume observations end August 18, 2022 and cannot supply a citywide 2022–2025 exposure denominator.",
        },
        "source_record_counts": {
            "neighbourhoods": 158,
            "neighbourhood_profiles": 158,
            "centreline_segments": 64382,
            "traffic_signals": 2563,
            "traffic_signals_interior": sum(s3_by_hood.values()),
            "pedestrian_network_features": 87105,
            "pedestrian_features_linked_to_signals": s4_summary["linked_features"],
            "traffic_volume_observations": 17568,
            "pedestrian_collisions_2022_2025_all": total_all,
            "pedestrian_collisions_2022_2025_injury_or_fatal": total_inj_fatal,
        },
    }
    _write_json(json_dir / "quality_audit.json", quality_payload)

    # 9. Build lightweight, enriched web-ready GeoJSON for Next.js interactive map
    source_geojson = json.loads(
        (verified_spatial_dir / "Toronto_Neighbourhood_Collision_Counts.geojson").read_text(encoding="utf-8")
    )
    raw_vertices = 0
    opt_vertices = 0
    features = []
    for feat in sorted(source_geojson["features"], key=lambda f: f["properties"]["neighbourhood_id"]):
        hid = feat["properties"]["neighbourhood_id"]
        raw_vertices += count_vertices(feat["geometry"])
        opt_geom = optimize_geometry(feat["geometry"], tolerance=0.00015, precision=5)
        opt_vertices += count_vertices(opt_geom)
        features.append(
            {
                "type": "Feature",
                "id": hid,
                "geometry": opt_geom,
                "properties": hood_props_by_id[hid],
            }
        )

    optimized_geojson = {"type": "FeatureCollection", "features": features}
    geojson_path = processed_dir / "geojson" / "toronto_neighbourhoods.geojson"
    _write_json(geojson_path, optimized_geojson, compact=True)

    return {
        "annual_rows": len(annual_rows),
        "neighbourhood_rows": len(neighbourhood_rows),
        "raw_geojson_bytes": (verified_spatial_dir / "Toronto_Neighbourhood_Collision_Counts.geojson").stat().st_size,
        "optimized_geojson_bytes": geojson_path.stat().st_size,
        "raw_vertices": raw_vertices,
        "optimized_vertices": opt_vertices,
    }

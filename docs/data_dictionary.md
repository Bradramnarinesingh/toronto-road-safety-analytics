# Data Dictionary

## 1. Core Database Tables (`core.*`, CRS: `EPSG:26917`)

| Table | Grain | Row Count (Verified) | Key Columns & Caveats |
| --- | --- | ---: | --- |
| `core.neighbourhoods` | 1 row per Toronto neighbourhood | 158 | `neighbourhood_id` (3-char zero-padded string, e.g., `'001'`), `neighbourhood_name`, `area_sq_km`, `geom` (`MultiPolygon, 26917`). |
| `core.neighbourhood_profiles` | 1 row per neighbourhood (2021 Census) | 158 | `population` (25% sample block), `pct_age_0_14`, `pct_age_65_plus`, `median_household_income` (2020 CAD). |
| `core.road_feature_classes` | 1 row per TCL feature code | 26 | Maps City of Toronto Centreline codes (`201100`–`208001`) to human-readable descriptions and `is_vehicular_road` boolean. |
| `core.centreline` | 1 row per linear segment | 64,382 | `road_id` (PK), `centreline_id` (source TCL ID), `linear_name_full`, `linear_name_full_legal`, `feature_code` (FK), `geom` (`MultiLineString, 26917`). |
| `core.traffic_collisions` | 1 row per unique `event_id` (2022–2025, pedestrian-involved) | 6,020 (4,416 injury/fatal) | `is_injury`, `fatalities`, generated `is_fatal` & `is_injury_or_fatal`, nullable `neighbourhood_id` (`242` injury/fatal rows are `NSA`). Coordinates are privacy-offset by TPS. |
| `core.traffic_signals` | 1 row per traffic signal | 2,563 (2,556 linked) | `signal_id` (`PX`), `midblock_route` (signal placement text, **not** a crash class), nullable `neighbourhood_id` assigned via unique `ST_Covers`. |
| `core.pedestrian_network` | 1 row per pedestrian line feature | 87,105 (3,617 PX-linked) | Sidewalks, crossings, walkways parsed from source WGS84 GeoJSON; linked to `signal_record_id` only when trimmed `PX` uniquely matches one signal. |
| `core.traffic_volume` | 1 row per 15-min directional interval | 17,568 (27 roads, 40 sessions) | Typed `time_start` / `time_end` (`2021-04-27 00:00` to `2022-08-18 23:45`), `volume_15min`, `road_id` (FK), `geom` (`Point, 26917`). Sampled context only. |

## 2. Processed Exports (`data/processed/`)

### CSV Exports (`data/processed/csv/`)
- `annual_summary.csv`: 4 rows (2022–2025) combining all-severity pedestrian collisions (`all_pedestrian_events`), `injury_or_fatal_events`, `injury_events`, `fatal_events`, `unassigned_events`, `pct_fatal_of_all`, and `pct_fatal_of_injury_or_fatal`.
- `severity_overlap.csv`: 3 rows showing exact overlap between `is_injury` and `is_fatal` (1 event has both).
- `neighbourhood_metrics.csv`: 158 rows with raw counts, annual breakdown (`injury_2022`..`injury_2025`), 2021 Census demographics, interior signal counts, clipped road/pedestrian lengths (km), and all three normalized rates + rankings (`rank_per_road_km`, `rank_per_ped_network_km`, `rank_per_1000_residents`).
- `top10_vs_other_neighbourhoods.csv`: 2 rows comparing Top 10 raw-injury neighbourhoods against the remaining 148 across demographics and sampled 2022 traffic volume sessions.
- `spatial_point_coverage_qa.csv`: 3 rows auditing agreement between privacy-offset points and published `HOOD_158` polygons (`S1`).
- `traffic_volume_coverage.csv`: 27 clean tabular rows summarizing sampled road segment observation counts and timestamps (raw WKB hex geometry removed).

### JSON & GeoJSON Exports (`data/processed/json/` & `data/processed/geojson/`)
- `json/overview.json`: KPI summary, headline leaders, and methodological caveats for dashboard hero cards.
- `json/trends.json`: Annual (`2022–2025`), monthly (`Jan–Dec`), day-of-week (`Mon–Sun`), and hourly (`0–23`) collision series.
- `json/neighbourhoods.json`: Complete array of 158 neighbourhood metric objects for sortable tables, search, and side-by-side comparison widgets.
- `json/comparison.json`: Top 10 vs. Other 148 group summary, Top 10 leaderboards per metric, and notable raw-vs-normalized rank-shift examples.
- `json/quality_audit.json`: Consolidated `S1`, `S4`, `J2`, severity overlap, and source record counts for a methodology/transparency drawer.
- `geojson/toronto_neighbourhoods.geojson`: Compact (~206 KB), RFC 7946 `EPSG:4326` `FeatureCollection` of all 158 Toronto neighbourhoods with full analytical properties embedded on every feature.

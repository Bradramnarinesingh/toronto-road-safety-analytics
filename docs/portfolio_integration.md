# Next.js Portfolio Integration Guide

This guide documents how to consume the validated JSON and GeoJSON exports from `data/processed/` inside [`Bradramnarinesingh/Portfolio-Website`](https://github.com/Bradramnarinesingh/Portfolio-Website) (`brad-portfolio/` — Next.js 16.1.7, React 19.2.4, TypeScript 5, Tailwind CSS 4, Framer Motion 12).

---

## 1. Static Data Assets

Copy the processed exports into `brad-portfolio/public/data/toronto-road-safety/` so Vercel serves them statically with edge caching and zero runtime database cost:

```text
brad-portfolio/
└── public/
    └── data/
        └── toronto-road-safety/
            ├── overview.json                  # ~2.0 KB — KPIs, leaders, caveats
            ├── trends.json                    # ~7.5 KB — Annual, monthly, DOW, hourly
            ├── neighbourhoods.json            # ~88 KB  — 158 neighbourhoods (all metrics)
            ├── comparison.json                # ~22 KB  — Top 10 vs 148 & rank shifts
            ├── quality_audit.json             # ~1.5 KB — S1, S4, J2 spatial QA metrics
            └── toronto_neighbourhoods.geojson # ~206 KB — Simplified 158-polygon WGS84 map
```

Total uncompressed static payload is **~327 KB** (~65–85 KB compressed over HTTP/2).

---

## 2. Project Card Entry (`brad-portfolio/lib/data.ts`)

```ts
{
  id: "01",
  title: "Toronto Road Safety Analytics",
  description:
    "Spatial data platform and PostgreSQL/PostGIS pipeline analyzing 6,020 pedestrian-involved collisions across 158 Toronto neighbourhoods (2022–2025), with automated QA, Docker reproducibility, and 206 KB web GeoJSON exports.",
  tech: ["PostgreSQL", "PostGIS", "Python", "Docker", "GeoJSON"],
  link: "/projects/toronto-road-safety",
  accent: "rgba(56, 189, 248, 0.18)",
},
```

*(In `brad-portfolio/components/sections/Work.tsx`, route internal `/` links through Next.js `<Link>` while keeping external `https://` URLs on `<a target="_blank" rel="noopener noreferrer">`.)*

---

## 3. TypeScript Interfaces (`brad-portfolio/lib/types/roadSafety.ts`)

```ts
export type MetricKey =
  | "injury_events"
  | "fatal_events"
  | "injury_events_per_road_km"
  | "injury_events_per_ped_network_km"
  | "injury_events_per_1000_residents";

export interface NeighbourhoodMetrics {
  neighbourhood_id: string;
  neighbourhood_name: string;
  raw_injury_rank: number;
  population: number;
  pct_age_0_14: number;
  pct_age_65_plus: number;
  median_household_income: number;
  injury_or_fatal_events: number;
  injury_events: number;
  fatal_events: number;
  injury_by_year: Record<"2022" | "2023" | "2024" | "2025", number>;
  signals_interior: number;
  road_km: number;
  pedestrian_network_km: number;
  injury_events_per_road_km: number;
  rank_per_road_km: number;
  injury_events_per_ped_network_km: number;
  rank_per_ped_network_km: number;
  injury_events_per_1000_residents: number;
  rank_per_1000_residents: number;
}

export interface RoadSafetyOverview {
  project: string;
  study_period: { start: string; end: string };
  analysis_crs: string;
  web_export_crs: string;
  kpis: {
    all_pedestrian_events: number;
    injury_or_fatal_events: number;
    injury_events: number;
    fatal_events: number;
    both_injury_and_fatal_events: number;
    fatal_share_of_all_pct: number;
    fatal_share_of_injury_or_fatal_pct: number;
    neighbourhoods_analyzed: number;
    linked_injury_or_fatal_events: number;
    linked_injury_events: number;
    linked_fatal_events: number;
    unassigned_nsa_events: number;
    unassigned_injury_events: number;
    unassigned_fatal_events: number;
    yoy_injury_change_2022_to_2025_pct: number;
  };
  caveats: string[];
}

export interface RoadSafetyTrends {
  annual: Array<{
    collision_year: number;
    all_pedestrian_events: number;
    injury_or_fatal_events: number;
    injury_events: number;
    fatal_events: number;
    unassigned_events: number;
    pct_fatal_of_all: number;
    pct_fatal_of_injury_or_fatal: number;
  }>;
  monthly: Array<{
    month: number;
    month_label: string;
    injury_or_fatal_events: number;
    injury_events: number;
    fatal_events: number;
  }>;
  day_of_week: Array<{
    day_of_week: string;
    injury_or_fatal_events: number;
    injury_events: number;
    fatal_events: number;
  }>;
  hourly: Array<{
    hour: number;
    injury_or_fatal_events: number;
    injury_events: number;
    fatal_events: number;
  }>;
}

export interface NeighbourhoodFeatureCollection {
  type: "FeatureCollection";
  features: Array<{
    type: "Feature";
    id: string;
    geometry: {
      type: "Polygon" | "MultiPolygon";
      coordinates: number[][][] | number[][][][];
    };
    properties: NeighbourhoodMetrics;
  }>;
}
```

---

## 4. Interactive Case Study Modules (`/projects/toronto-road-safety`)

### 1. Interactive Toronto Neighbourhood Choropleth Map
- **Rendering**: Lightweight SVG via `d3-geo` (`geoMercator().fitSize(...)` — no API keys, aligns seamlessly with the portfolio's dark styling) or `maplibre-gl` with a dark vector basemap.
- **Metric Switcher** (`MetricKey`):
  1. Raw Injury Collisions (`0, 1–10, 11–25, 26–45, 46–65, 66+`)
  2. Per Vehicular Road km (`<0.5, 0.5–0.9, 0.9–1.5, 1.5–2.5, 2.5+`)
  3. Per Pedestrian-Network km
  4. Per 1,000 Residents
  5. Fatal Collision Events (`0, 1, 2, 3`)
- **Inspector Drawer**: Clicking any polygon displays its 2022–2025 sparkline (`injury_by_year`), all four rankings side by side, interior traffic signals, road and pedestrian kilometres, and 2021 Census demographics.

### 2. Collision Trends & Seasonality
- Powered by `trends.json`:
  - **Annual Trend (2022–2025)**: Injury counts (`922 → 1,124 → 1,173 → 1,104`) paired with fatal share of all 6,020 reported events (`1.65% → 1.91% → 1.41% → 1.32%`).
  - **Monthly Seasonality**: Highlights the Q4 surge (**Oct: 471, Nov: 486, Dec: 550** — 34.1% of annual events) versus summer lows (**May: 291, Jun: 300, Jul: 299**).
  - **Day-of-Week & Hourly Tabs**: Shows mid-week commuter peaks (`Tue–Thu: 742–749`) versus weekend lows (`Sun: 409`).

### 3. Neighbourhood Comparator & Rank-Shift Explorer
- Powered by `neighbourhoods.json` and `comparison.json`:
  - Side-by-side picker comparing any two neighbourhoods (default: **Wexford/Maryvale (#1 raw)** vs. **Yonge-Bay Corridor (#1 normalized)**).
  - Rank-shift slope visualization illustrating how road-length normalization shifts suburban versus downtown corridors (e.g., West Humber-Clairville `#2 → #131`, North Toronto `#128 → #2`).
  - Top 10 vs. Other 148 demographic summary cards (`mean population 25,265 vs 16,950`, `age 65+: 15.46% vs 16.81%`, `2020 median household income: CAD 80,000 vs CAD 89,575`).

### 4. Data Quality & Methodology Panel
- Powered by `quality_audit.json` and `overview.caveats`: surfaces `S1` coordinate coverage (`3,505` covered, `669` privacy-offset outside polygon, `242` `NSA`), `S4` 25 m PX linkage accuracy (`3,565 / 3,617`), and the explicit scope note on intersection-versus-midblock classification.

---

## 5. Server Loader Example (`brad-portfolio/lib/roadSafety.ts`)

```ts
import fs from "node:fs/promises";
import path from "node:path";
import type {
  NeighbourhoodFeatureCollection,
  NeighbourhoodMetrics,
  RoadSafetyOverview,
  RoadSafetyTrends,
} from "./types/roadSafety";

const DATA_DIR = path.join(process.cwd(), "public", "data", "toronto-road-safety");

export async function loadRoadSafetyData() {
  const [overviewRaw, trendsRaw, hoodsRaw, geojsonRaw] = await Promise.all([
    fs.readFile(path.join(DATA_DIR, "overview.json"), "utf8"),
    fs.readFile(path.join(DATA_DIR, "trends.json"), "utf8"),
    fs.readFile(path.join(DATA_DIR, "neighbourhoods.json"), "utf8"),
    fs.readFile(path.join(DATA_DIR, "toronto_neighbourhoods.geojson"), "utf8"),
  ]);

  return {
    overview: JSON.parse(overviewRaw) as RoadSafetyOverview,
    trends: JSON.parse(trendsRaw) as RoadSafetyTrends,
    neighbourhoods: JSON.parse(hoodsRaw) as NeighbourhoodMetrics[],
    geojson: JSON.parse(geojsonRaw) as NeighbourhoodFeatureCollection,
  };
}
```

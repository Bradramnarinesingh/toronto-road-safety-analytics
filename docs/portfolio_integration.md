# Next.js Portfolio Integration Guide (`Bradramnarinesingh/Portfolio-Website`)

This guide is tailored directly to the existing Next.js 16 application inside [`Bradramnarinesingh/Portfolio-Website`](https://github.com/Bradramnarinesingh/Portfolio-Website) (`brad-portfolio/` — Next.js 16.1.7, React 19.2.4, TypeScript 5, Tailwind CSS 4, Framer Motion 12).

---

## 1. Static Data Placement (Zero Backend Required)

Copy the validated JSON and GeoJSON exports from `data/processed/` into your portfolio's `public/` directory so Vercel serves them statically with edge caching:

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

Total static payload for the entire interactive case study is **~327 KB uncompressed** (~65–85 KB Brotli/gzipped on Vercel) — zero runtime database cost and instant page loads.

---

## 2. Add Project Card to `brad-portfolio/lib/data.ts`

Insert the following entry into `projects: Project[]` in `brad-portfolio/lib/data.ts`:

```ts
{
  id: "01", // Renumber existing items 02..04, or use "04" if appending
  title: "Toronto Road Safety Analytics",
  description:
    "Engineered a reproducible PostgreSQL/PostGIS spatial ETL pipeline analyzing 4,416 pedestrian injury and fatal collisions across 158 Toronto neighbourhoods (2022–2025), with Docker, automated QA validation, and 206 KB web GeoJSON exports.",
  tech: ["PostgreSQL", "PostGIS", "Python", "Docker", "GeoJSON"],
  link: "/projects/toronto-road-safety", // Or GitHub URL until the interactive route is live
  accent: "rgba(56, 189, 248, 0.18)",
},
```

*(Note: In `brad-portfolio/components/sections/Work.tsx`, internal links starting with `/` should use Next.js `<Link href={project.link}>` instead of `<a target="_blank">`, while keeping external `https://` links opening in a new tab.)*

---

## 3. TypeScript Interfaces (`brad-portfolio/lib/types/roadSafety.ts`)

These types match `data/processed/json/*.json` and `data/processed/geojson/toronto_neighbourhoods.geojson` verbatim:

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

## 4. Recommended Interactive Case Study Architecture (`/projects/toronto-road-safety`)

Build a dedicated App Router page at `brad-portfolio/app/projects/toronto-road-safety/page.tsx` that loads the static JSON/GeoJSON on the server (or lazily on the client) and renders four employer-impressive interactive modules:

### Module 1: Interactive Toronto Neighbourhood Choropleth Map
- **Rendering approach**: Either **zero-dependency SVG projection** (using `d3-geo`'s `geoMercator().fitSize(...)` — tiny ~12 KB bundle, matches your portfolio's dark aesthetic seamlessly with CSS transitions and zero Mapbox API key!) OR `maplibre-gl` / `react-map-gl` with a free Carto Dark Matter basemap.
- **Metric Switcher Controls** (`MetricKey`):
  1. **Raw Injury Collisions** (`injury_events`, breaks: `0, 1–10, 11–25, 26–45, 46–65, 66+`)
  2. **Per Vehicular Road km** (`injury_events_per_road_km`, breaks: `<0.5, 0.5–0.9, 0.9–1.5, 1.5–2.5, 2.5+`)
  3. **Per Pedestrian-Network km** (`injury_events_per_ped_network_km`)
  4. **Per 1,000 Residents** (`injury_events_per_1000_residents`)
  5. **Fatal Collision Events** (`fatal_events`, discrete: `0, 1, 2, 3`)
- **Interaction**: Hover tooltip showing neighbourhood name, active metric value, and rank (`#X / 158`); clicking any polygon opens a detail card with the 4-year sparkline (`injury_by_year`), all 4 rankings side by side, interior traffic signals, road km, pedestrian km, and 2021 Census demographics.

### Module 2: Collision Trends & Seasonality Explorer
- Powered by `trends.json` (render with `recharts` or lightweight custom SVG bars styled with your `--accent` tokens):
  - **Annual Trend (2022–2025)**: Bar/line combo showing injury events (`922 → 1,124 → 1,173 → 1,104`) alongside fatal share of all 6,020 reported pedestrian collisions (`1.65% → 1.91% → 1.41% → 1.32%`).
  - **Monthly Seasonality**: Highlights the sharp Q4 surge (**Oct: 471, Nov: 486, Dec: 550** — 34.1% of annual events during shorter autumn/winter daylight hours) vs. summer lows (**May: 291, Jun: 300, Jul: 299**).
  - **Day-of-Week & Hourly Profile**: Toggleable tabs showing weekday commuter peaks (`Tue–Thu: 742–749`) vs. weekend lows (`Sun: 409`).

### Module 3: Neighbourhood Comparator & Normalization Rank-Shift Explorer
- Powered by `neighbourhoods.json` and `comparison.json`:
  - **Two-Neighbourhood Picker**: Select any two of the 158 neighbourhoods (default: **Wexford/Maryvale (#1 raw)** vs. **Yonge-Bay Corridor (#1 normalized)**) to compare raw counts, road km, pedestrian-network km, signals, population, income, and rank shifts side by side.
  - **Rank-Shift Slope Chart**: Visualize `comparison.notable_rank_shifts` showing how normalizing by road km flips suburban vs. downtown rankings (e.g., West Humber-Clairville `#2 → #131`, North Toronto `#128 → #2`, Yonge-Bay Corridor `#6 → #1`).
  - **Top 10 vs. Other 148 Summary Cards**: Displays the Q5 demographic comparison (`mean population 25,265 vs 16,950`, `age 65+: 15.46% vs 16.81%`, `2020 median household income: $80,000 vs $89,575`) alongside explicit traffic-volume sample coverage disclaimers.

### Module 4: Data Quality & Methodology Transparency Drawer
- Powered by `quality_audit.json` and `overview.caveats`:
  - Explicitly surfaces the `S1` spatial audit (`3,505` covered, `669` privacy-offset outside polygon, `242` `NSA` unassigned), the `S4` 25 m PX linkage audit (`3,565 / 3,617` within 25 m), and why intersection-vs-midblock attribution is responsibly left unresolved. Surfacing data governance caveats directly in the UI is a strong signal to senior data & engineering reviewers.

---

## 5. Minimal Loader Example (`brad-portfolio/lib/roadSafety.ts`)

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

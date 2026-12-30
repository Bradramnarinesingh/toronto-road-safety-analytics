# Entity-Relationship Diagram & Relational Modelling

![Core Schema ERD](assets/erd_diagram.svg)

## Mermaid Core Schema ERD

```mermaid
erDiagram
    NEIGHBOURHOODS {
        varchar(3) neighbourhood_id PK
        varchar(100) neighbourhood_name
        numeric area_sq_km
        geometry_MultiPolygon_26917 geom
    }

    NEIGHBOURHOOD_PROFILES {
        varchar(3) neighbourhood_id PK,FK
        integer population
        numeric pct_age_0_14
        numeric pct_age_65_plus
        numeric median_household_income
        smallint census_year
    }

    TRAFFIC_COLLISIONS {
        varchar(17) event_id PK
        date collision_date
        smallint collision_year
        smallint collision_month
        varchar(10) day_of_week
        smallint collision_hour
        boolean is_pedestrian
        boolean is_injury
        integer fatalities
        boolean is_fatal
        boolean is_injury_or_fatal
        varchar(3) neighbourhood_id FK
        geometry_Point_26917 geom
    }

    TRAFFIC_SIGNALS {
        integer signal_record_id PK
        varchar(80) signal_id
        varchar(80) main_street
        varchar(80) midblock_route
        bigint node_id
        varchar(3) neighbourhood_id FK
        geometry_Point_26917 geom
    }

    PEDESTRIAN_NETWORK {
        bigint pedestrian_feature_id PK
        text road_type
        text crosswalk
        text signal_id
        integer signal_record_id FK
        geometry_MultiLineString_26917 geom
    }

    ROAD_FEATURE_CLASSES {
        integer feature_code PK
        varchar(80) feature_description
        boolean is_vehicular_road
    }

    CENTRELINE {
        integer road_id PK
        bigint centreline_id
        varchar(80) linear_name_full
        varchar(80) linear_name_full_legal
        integer feature_code FK
        bigint from_intersection_id
        bigint to_intersection_id
        geometry_MultiLineString_26917 geom
    }

    TRAFFIC_VOLUME {
        bigint observation_id PK
        text count_id
        text location_name
        integer road_id FK
        timestamp time_start
        timestamp time_end
        varchar(20) direction
        integer volume_15min
        geometry_Point_26917 geom
    }

    NEIGHBOURHOODS ||--o| NEIGHBOURHOOD_PROFILES : "1:1 census link"
    NEIGHBOURHOODS ||--o{ TRAFFIC_COLLISIONS : "published HOOD_158"
    NEIGHBOURHOODS ||--o{ TRAFFIC_SIGNALS : "unique ST_Covers"
    TRAFFIC_SIGNALS ||--o{ PEDESTRIAN_NETWORK : "unique PX link"
    ROAD_FEATURE_CLASSES ||--o{ CENTRELINE : "road taxonomy"
    CENTRELINE ||--o{ TRAFFIC_VOLUME : "unique centreline_id"
```

## Key Modelling Decisions

- **8 normalized tables, 8 primary keys, 6 declared foreign keys**: Enforces referential integrity across administrative boundaries, demographic profiles, road taxonomy, centreline segments, collision events, traffic signals, pedestrian features, and traffic-volume intervals.
- **Nullable child foreign keys preserve data-quality transparency**: Collisions lacking a valid neighbourhood (`242` `NSA` events), signals lying outside polygon interiors (`7` records), and unlinked pedestrian segments remain explicitly queryable rather than silently dropped.
- **Many-to-many spatial overlay kept as a query relationship**: `core.neighbourhoods` and `core.centreline` (as well as `core.pedestrian_network`) interact via `ST_Intersects` and `ST_Intersection` rather than an artificial single-neighbourhood foreign key, preventing line-length misattribution across boundaries.
- **Normalized road taxonomy (`core.road_feature_classes`)**: Separates the 26 City of Toronto Centreline feature classes into a typed lookup table with `is_vehicular_road`, ensuring `Q4` road-length normalization excludes trails, railways, waterways, and pending features through a relational join.
- **Strict domain constraints & typed temporal columns**: Uses `BOOLEAN` flags, `STORED` generated severity indicators (`is_fatal`, `is_injury_or_fatal`), non-negative count checks, `TIMESTAMP WITHOUT TIME ZONE` intervals with `CHECK (time_end >= time_start)`, and strict `EPSG:26917` geometry subtypes (`MultiPolygon`, `MultiLineString`, `Point`).

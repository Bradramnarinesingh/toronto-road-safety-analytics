# Entity-Relationship Diagram & Schema Evolution

![Updated Core Schema ERD](assets/erd_diagram.svg)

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

> **Spatial Query Relationship (not a declared FK)**: `core.neighbourhoods` and `core.centreline` (as well as `core.pedestrian_network`) have a many-to-many spatial intersection relationship (`ST_Intersects`). Segments crossing or running along shared boundaries are clipped via `ST_Intersection` rather than assigned an artificial single-neighbourhood foreign key.

## Schema Improvements vs. Original Academic ERD

| Area | Original Academic Schema (`GGR381`) | Refactored Production Schema |
| --- | --- | --- |
| Table count & constraints | 7 tables, 7 PKs, 5 FKs | **8 tables, 8 PKs, 6 FKs** + `CHECK` constraints on dates, counts, percentages, and time intervals |
| Road class filtering (`Q4`) | 14 hardcoded integer literals (`201100, 201101, ...`) inside query | Normalized `core.road_feature_classes` reference table with `is_vehicular_road` flag and FK from `core.centreline` |
| Collision scope & flags | Pre-filtered to 4,416 rows; `'YES'`/`'NO'` strings; forced `Q2` back to `raw.*` | Stores all 6,020 deduplicated 2022–2025 pedestrian events with `BOOLEAN` flags and `STORED` generated columns (`is_fatal`, `is_injury_or_fatal`) |
| Traffic volume timestamps & coords | `time_start` / `time_end` stored as `TEXT`; coords dropped (forced `Q5` to join `raw.*`) | Typed `TIMESTAMP WITHOUT TIME ZONE` + interval `CHECK` + `geometry(Point, 26917)` directly in `core.traffic_volume` |
| Geometry subtypes | Generic `geometry(Geometry, 26917)` on 3 tables | Strict typed `MultiPolygon`, `MultiLineString`, and `Point` in `EPSG:26917` with `ST_IsValid`/`ST_MakeValid` guard |
| Column naming | Shapefile-truncated `linear_4`, `linear_5` | Descriptive `linear_name_full`, `linear_name_full_legal` matching Toronto Open Data dictionary |
| Indexing | 5 GiST indexes created post-ETL; 0 B-tree FK indexes | Pre-ETL `neighbourhoods` GiST + 6 GiST indexes + 7 B-tree/partial indexes on FKs & filters |

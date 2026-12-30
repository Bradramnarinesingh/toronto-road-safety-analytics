-- =============================================================================
-- Stage 03.01: Load Neighbourhood Polygons & Reshaped 2021 Census Profiles
-- =============================================================================
-- Builds core.neighbourhoods first AND creates its GiST spatial index
-- immediately so subsequent spatial joins (e.g., traffic_signals assignment)
-- leverage indexed bounding-box lookups instead of full sequential scans.
-- =============================================================================

BEGIN;

TRUNCATE TABLE core.neighbourhood_profiles, core.neighbourhoods RESTART IDENTITY CASCADE;

INSERT INTO core.neighbourhoods (neighbourhood_id, neighbourhood_name, area_sq_km, geom)
SELECT
    TRIM(area_sh5) AS neighbourhood_id,
    TRIM(area_na7) AS neighbourhood_name,
    ROUND((ST_Area(reprojected.geom) / 1000000.0)::numeric, 4) AS area_sq_km,
    reprojected.geom
FROM raw.neighbourhoods r
CROSS JOIN LATERAL (
    SELECT ST_Multi(
               CASE
                   WHEN ST_IsValid(ST_Transform(r.geom, 26917))
                   THEN ST_Transform(r.geom, 26917)
                   ELSE ST_MakeValid(ST_Transform(r.geom, 26917))
               END
           )::geometry(MultiPolygon, 26917) AS geom
) AS reprojected;

-- Build GiST index immediately so Stage 03.02 signal assignment uses it!
CREATE INDEX IF NOT EXISTS idx_neighbourhoods_geom
    ON core.neighbourhoods USING GIST (geom);

ANALYZE core.neighbourhoods;

-- Unpivot the 158-column wide census sheet into 1 row per neighbourhood.
-- DISTINCT ON (btrim(label)) ordered by physical ctid preserves the first
-- occurrence of each label (25% sample age-group block).
WITH selected_rows AS (
    SELECT DISTINCT ON (btrim(label))
           p.*
    FROM raw.profiles_wide AS p
    WHERE btrim(label) IN (
        'Neighbourhood Number',
        'Total - Age groups of the population - 25% sample data',
        '0 to 14 years',
        '65 years and over',
        'Median total income of household in 2020 ($)'
    )
    ORDER BY btrim(label), p.ctid
),
unpivoted AS (
    SELECT
        btrim(r.label) AS label,
        c.key          AS column_id,
        btrim(c.value) AS value
    FROM selected_rows AS r
    CROSS JOIN LATERAL jsonb_each_text(to_jsonb(r) - 'label') AS c
),
pivoted AS (
    SELECT
        column_id,
        MAX(value) FILTER (WHERE label = 'Neighbourhood Number') AS hood_code,
        MAX(REPLACE(value, ',', '')::integer) FILTER (
            WHERE label = 'Total - Age groups of the population - 25% sample data'
        ) AS population,
        MAX(REPLACE(value, ',', '')::integer) FILTER (
            WHERE label = '0 to 14 years'
        ) AS age_0_14,
        MAX(REPLACE(value, ',', '')::integer) FILTER (
            WHERE label = '65 years and over'
        ) AS age_65_plus,
        MAX(REPLACE(value, ',', '')::numeric) FILTER (
            WHERE label = 'Median total income of household in 2020 ($)'
        ) AS median_household_income
    FROM unpivoted
    GROUP BY column_id
)
INSERT INTO core.neighbourhood_profiles (
    neighbourhood_id,
    population,
    pct_age_0_14,
    pct_age_65_plus,
    median_household_income,
    census_year
)
SELECT
    n.neighbourhood_id,
    p.population,
    ROUND(100.0 * p.age_0_14 / NULLIF(p.population, 0), 3)    AS pct_age_0_14,
    ROUND(100.0 * p.age_65_plus / NULLIF(p.population, 0), 3) AS pct_age_65_plus,
    p.median_household_income,
    2021
FROM pivoted AS p
INNER JOIN core.neighbourhoods AS n
    ON ltrim(n.neighbourhood_id, '0') = ltrim(p.hood_code, '0');

COMMIT;

-- =============================================================================
-- Stage 01.00: Extensions and Schemas
-- =============================================================================
-- Idempotent initialization of PostGIS and logical pipeline schemas:
--   raw       : Unmodified staging tables loaded directly from source files
--   core      : Cleaned, typed, normalized, spatially indexed relational tables
--   analytics : Views and materialized summaries for reporting & web exports
--   qa        : Automated data-quality check results and audit logs
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS postgis;

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS core;
CREATE SCHEMA IF NOT EXISTS analytics;
CREATE SCHEMA IF NOT EXISTS qa;

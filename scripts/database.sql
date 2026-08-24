-- Canonical medallion bootstrap (skeleton contract).
-- Logical database name: DataWarehouse. Schemas: bronze, silver, gold.
-- On DuckDB (local mock), DROP/CREATE DATABASE are no-ops handled by bootstrap;
-- schemas below are the portable contract. Fabric Warehouse applies the full script.
-- Additive DDL: scripts/migrations/V####__*.sql

-- Fabric Warehouse / SQL endpoint:
-- DROP DATABASE IF EXISTS DataWarehouse;
-- CREATE DATABASE DataWarehouse;
-- USE DataWarehouse;

CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;

-- Platform control planes (extension of original skeleton)
CREATE SCHEMA IF NOT EXISTS ctl;
CREATE SCHEMA IF NOT EXISTS qa;
CREATE SCHEMA IF NOT EXISTS support;
CREATE SCHEMA IF NOT EXISTS ops;
CREATE SCHEMA IF NOT EXISTS stg;

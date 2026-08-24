-- Canonical medallion bootstrap (skeleton contract).
-- Safe to re-run: drops and recreates the logical database/schemas.
-- Prefer versioned migrations in scripts/migrations/ for additive changes.
-- Local runtime applies this script to DuckDB; Fabric applies via Warehouse/Lakehouse SQL.

DROP DATABASE IF EXISTS DataWarehouse;
CREATE DATABASE DataWarehouse;

-- DuckDB / engines without USE: schemas created in the attached database context.
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;

-- Control / quality / support schemas (extensions beyond original skeleton).
CREATE SCHEMA IF NOT EXISTS ctl;
CREATE SCHEMA IF NOT EXISTS qa;
CREATE SCHEMA IF NOT EXISTS support;
CREATE SCHEMA IF NOT EXISTS ops;

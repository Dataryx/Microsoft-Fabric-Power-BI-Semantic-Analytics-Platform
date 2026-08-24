-- V0002: quarantine schemas and tables

CREATE SCHEMA IF NOT EXISTS bronze_quarantine;
CREATE SCHEMA IF NOT EXISTS silver_quarantine;
CREATE SCHEMA IF NOT EXISTS gold_quarantine;

CREATE TABLE IF NOT EXISTS bronze_quarantine.pos_order_lines (
  quarantine_id VARCHAR PRIMARY KEY,
  rule_id VARCHAR NOT NULL,
  severity VARCHAR NOT NULL,
  batch_id VARCHAR NOT NULL,
  quarantined_at_utc TIMESTAMPTZ NOT NULL,
  payload_json VARCHAR NOT NULL,
  resolved BOOLEAN DEFAULT FALSE,
  resolved_at_utc TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS silver_quarantine.entity (
  quarantine_id VARCHAR PRIMARY KEY,
  table_name VARCHAR NOT NULL,
  rule_id VARCHAR NOT NULL,
  severity VARCHAR NOT NULL,
  batch_id VARCHAR NOT NULL,
  quarantined_at_utc TIMESTAMPTZ NOT NULL,
  payload_json VARCHAR NOT NULL,
  resolved BOOLEAN DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS gold_quarantine.entity (
  quarantine_id VARCHAR PRIMARY KEY,
  table_name VARCHAR NOT NULL,
  rule_id VARCHAR NOT NULL,
  severity VARCHAR NOT NULL,
  batch_id VARCHAR NOT NULL,
  quarantined_at_utc TIMESTAMPTZ NOT NULL,
  payload_json VARCHAR NOT NULL,
  resolved BOOLEAN DEFAULT FALSE
);

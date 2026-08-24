-- V0001: control, quality, ops, support tables

CREATE SEQUENCE IF NOT EXISTS ops_log_seq START 1;
CREATE SEQUENCE IF NOT EXISTS ops_alert_seq START 1;
CREATE SEQUENCE IF NOT EXISTS ops_metric_seq START 1;

CREATE TABLE IF NOT EXISTS ctl.etl_run (
  run_id VARCHAR PRIMARY KEY,
  trigger_type VARCHAR NOT NULL,
  status VARCHAR NOT NULL,
  started_at_utc TIMESTAMPTZ NOT NULL,
  ended_at_utc TIMESTAMPTZ,
  duration_ms BIGINT,
  git_sha VARCHAR
);

CREATE TABLE IF NOT EXISTS ctl.etl_run_step (
  step_id VARCHAR PRIMARY KEY,
  run_id VARCHAR NOT NULL,
  step_name VARCHAR NOT NULL,
  status VARCHAR NOT NULL,
  started_at_utc TIMESTAMPTZ NOT NULL,
  ended_at_utc TIMESTAMPTZ,
  duration_ms BIGINT,
  rows_read BIGINT DEFAULT 0,
  rows_written BIGINT DEFAULT 0,
  rows_rejected BIGINT DEFAULT 0,
  message VARCHAR
);

CREATE TABLE IF NOT EXISTS ctl.etl_watermark (
  source_id VARCHAR PRIMARY KEY,
  watermark_value VARCHAR,
  updated_at_utc TIMESTAMPTZ NOT NULL,
  last_batch_id VARCHAR,
  last_run_id VARCHAR
);

CREATE TABLE IF NOT EXISTS ctl.etl_batch_audit (
  batch_id VARCHAR PRIMARY KEY,
  run_id VARCHAR NOT NULL,
  source_id VARCHAR NOT NULL,
  load_mode VARCHAR NOT NULL,
  rows_read BIGINT,
  rows_written BIGINT,
  rows_rejected BIGINT,
  started_at_utc TIMESTAMPTZ,
  ended_at_utc TIMESTAMPTZ,
  status VARCHAR,
  git_sha VARCHAR
);

CREATE TABLE IF NOT EXISTS ctl.known_good_snapshot (
  layer VARCHAR NOT NULL,
  table_name VARCHAR NOT NULL,
  snapshot_id VARCHAR NOT NULL,
  run_id VARCHAR NOT NULL,
  created_at_utc TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (layer, table_name)
);

CREATE TABLE IF NOT EXISTS qa.quality_results (
  result_id VARCHAR PRIMARY KEY,
  run_id VARCHAR NOT NULL,
  rule_id VARCHAR NOT NULL,
  table_name VARCHAR NOT NULL,
  severity VARCHAR NOT NULL,
  passed BOOLEAN NOT NULL,
  observed_value DOUBLE,
  threshold_value DOUBLE,
  rows_evaluated BIGINT,
  rows_failed BIGINT,
  executed_at_utc TIMESTAMPTZ NOT NULL,
  git_sha VARCHAR,
  gate_name VARCHAR,
  message VARCHAR
);

CREATE TABLE IF NOT EXISTS qa.gate_outcome (
  gate_id VARCHAR PRIMARY KEY,
  run_id VARCHAR NOT NULL,
  gate_name VARCHAR NOT NULL,
  status VARCHAR NOT NULL,
  blocking_failures INTEGER NOT NULL,
  warning_failures INTEGER NOT NULL,
  artifact_path VARCHAR,
  executed_at_utc TIMESTAMPTZ NOT NULL,
  git_sha VARCHAR
);

CREATE TABLE IF NOT EXISTS ops.structured_log (
  log_id BIGINT PRIMARY KEY DEFAULT nextval('ops_log_seq'),
  run_id VARCHAR,
  step VARCHAR,
  severity VARCHAR NOT NULL,
  code VARCHAR NOT NULL,
  message VARCHAR NOT NULL,
  context_json VARCHAR,
  ts_utc TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS ops.alert_event (
  alert_id BIGINT PRIMARY KEY DEFAULT nextval('ops_alert_seq'),
  severity VARCHAR NOT NULL,
  title VARCHAR NOT NULL,
  body VARCHAR,
  runbook VARCHAR,
  context_json VARCHAR,
  ts_utc TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS ops.metric_sample (
  metric_id BIGINT PRIMARY KEY DEFAULT nextval('ops_metric_seq'),
  metric_name VARCHAR NOT NULL,
  metric_value DOUBLE NOT NULL,
  dimensions_json VARCHAR,
  ts_utc TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS support.ticket (
  ticket_id VARCHAR PRIMARY KEY,
  opened_at_utc TIMESTAMPTZ NOT NULL,
  reporter VARCHAR,
  business_unit VARCHAR,
  channel VARCHAR NOT NULL,
  severity VARCHAR NOT NULL,
  category VARCHAR,
  subcategory VARCHAR,
  affected_assets VARCHAR,
  linked_run_id VARCHAR,
  linked_rule_id VARCHAR,
  assignee VARCHAR,
  support_tier VARCHAR,
  status VARCHAR NOT NULL,
  escalated BOOLEAN DEFAULT FALSE,
  escalated_at_utc TIMESTAMPTZ,
  first_response_at TIMESTAMPTZ,
  resolved_at_utc TIMESTAMPTZ,
  closed_at_utc TIMESTAMPTZ,
  resolution_code VARCHAR,
  root_cause_id VARCHAR,
  problem_id VARCHAR,
  sla_target_at TIMESTAMPTZ,
  sla_met BOOLEAN,
  recurrence_key VARCHAR,
  preventive_action_id VARCHAR,
  title VARCHAR,
  description VARCHAR
);

CREATE TABLE IF NOT EXISTS support.problem (
  problem_id VARCHAR PRIMARY KEY,
  recurrence_key VARCHAR NOT NULL,
  opened_at_utc TIMESTAMPTZ NOT NULL,
  status VARCHAR NOT NULL,
  occurrence_count INTEGER NOT NULL,
  permanent_fix VARCHAR,
  linked_rule_id VARCHAR
);

CREATE TABLE IF NOT EXISTS support.known_error (
  kedb_id VARCHAR PRIMARY KEY,
  symptom VARCHAR NOT NULL,
  diagnostic_steps VARCHAR,
  workaround VARCHAR,
  permanent_fix_status VARCHAR,
  recurrence_key VARCHAR
);

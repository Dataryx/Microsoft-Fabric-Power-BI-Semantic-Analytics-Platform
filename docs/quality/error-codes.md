# Error code catalog

| Code | Cause | Blast radius | Auto remediation | Runbook |
| --- | --- | --- | --- | --- |
| GATE_BLOCK | Blocking quality rule failed | Layer promotion stopped | Quarantine + ticket | RB-GATE-002 |
| SCHEMA_DRIFT | Contract mismatch | Source ingest | None | RB-SCHEMA-001 |
| RI_ORPHAN | FK not in dimension | Facts incomplete risk | Quarantine | RB-RI-001 |
| BIZ_NET_IDENTITY | net != gross - discount | Margin KPIs wrong | Quarantine | RB-BIZ-001 |
| VOL_ANOMALY | Row count out of band | Feed failure | Ticket | RB-VOL-001 |
| FRESH_BREACH | Lag > SLO | Stale reports | Ticket | RB-FRESH-001 |
| RECON_VAR | Control total variance | Trust | Block/warn per rule | RB-RECON-001 |
| PIPE_FAIL | Unhandled exception | Run aborted | Retry transient | RB-PIPE-001 |
| SUPPORT_RATE_LOW | Resolution rate < 96% | SLA risk | Alert | RB-SUPPORT-001 |

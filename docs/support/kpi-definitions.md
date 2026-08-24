# Support KPI definitions

## Resolution Rate %

```
Resolution Rate % = DIVIDE ( [Tickets Resolved Within SLA], [Tickets Due In Period] )
```

Evaluated on a rolling 30-day window and per calendar month.

### Tickets Due In Period

Tickets whose `sla_target_at` falls in the period, excluding `cancelled`.

Reopens: a reopened ticket creates a new due clock; the original closed ticket remains counted in its period.

Third-party blocked: still counts as due; `sla_met` is false if resolved after target (see SEED-0008). Do not exclude from denominator.

### Tickets Resolved Within SLA

Subset of due tickets where `sla_met = TRUE` (`resolved_at_utc <= sla_target_at`).

## MTTA

Median (`first_response_at - opened_at_utc`) for tickets with a first response.

## MTTR

Median (`resolved_at_utc - opened_at_utc`) by severity.

## Reopen Rate

Reopened tickets / closed tickets in period.

## Early-warning alert

Alert when rolling resolution rate **< 96%** (commitment is 95%). Runbook: `docs/runbooks/RB-SUPPORT-001.md`.

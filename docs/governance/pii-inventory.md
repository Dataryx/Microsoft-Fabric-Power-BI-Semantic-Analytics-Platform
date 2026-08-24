# PII inventory

| Column | Source | Masked layer | Method | Retention |
| --- | --- | --- | --- | --- |
| email | crm.customers | silver | mask_email | 400d bronze raw; token retained in gold path only as masked |
| phone | crm.customers | silver | mask_phone | same |
| national_id | crm.customers | silver | HMAC token | raw purged with bronze retention |

Deletion procedure: `docs/runbooks/RB-LAD-001.md` companion — open Sev2, purge bronze matching tokens, rebuild silver/gold under gates.

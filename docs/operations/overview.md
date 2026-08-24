# Operations notes

## Refresh schedule

- Hourly incremental (watermark)
- Daily full gold dims 02:00 UTC
- Semantic framing after gold gate

## SLOs

- 99% refreshes complete by 06:00 UTC
- Freshness lag < 2h business hours
- Resolution rate ≥ 95% (alert < 96%)

## Maintenance

- OPTIMIZE/VACUUM weekly on gold Delta (live Fabric job stub: `fabric/lakehouse/jobs/optimize_gold.json`)
- Capacity scale/pause: pause non-prod nights; prod scale for month-end

## On-call

Primary: platform data engineering. Sev1 page within 15 minutes.

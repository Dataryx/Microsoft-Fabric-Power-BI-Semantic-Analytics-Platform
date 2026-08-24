# Onboarding

## New platform engineer

1. Read `README.md`, `docs/ASSUMPTIONS.md`, `docs/architecture/overview.md`
2. `pip install -r requirements.txt` && `python scripts/bootstrap_env.py --env dev`
3. `python scripts/datagen/generate_synthetic.py --clean`
4. `python -m pytest tests -q`
5. Skim ADRs and `docs/runbooks/`

## New report author

1. Use certified **RetailSales** model in prod
2. Prefer measures in display folders; never create implicit measures
3. Read measure descriptions (contract) and `docs/architecture/dimensional-model.md`
4. Respect RLS; Store Associates cannot see Cost/Margin

## Support engineer

1. `docs/support/kpi-definitions.md` + KEDB
2. Automated tickets arrive with `linked_run_id` / `linked_rule_id`
3. Follow severity matrix and escalation ladder

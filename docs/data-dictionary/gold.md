# Data dictionary (gold + measures)

Generated contract — keep in sync with TMDL and `semantic-model/dax/measures.yaml`.

## gold.fact_sales

| Column | Definition | Grain |
| --- | --- | --- |
| sales_key | Deterministic surrogate | order line |
| store_key / product_key / customer_key | Dim FKs (-1 unknown) | |
| order_date_key | yyyyMMdd | |
| quantity | Units | additive |
| net_amount_usd | Gross − discount in USD | additive |
| margin_amount_usd | Net − cost | additive; OLS |

Owner: platform-data-eng. Refresh: hourly incremental. Rules: see `quality/rules/gold_tables.yaml`.

## Measures

See `semantic-model/dax/measures.yaml` for name, format, folder, description, and SQL equivalent used in tests.

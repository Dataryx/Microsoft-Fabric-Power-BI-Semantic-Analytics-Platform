# Dimensional Model Specification — Retail Sales & Inventory

## Business questions answered

1. Net sales and margin by region / store / product / time
2. Stockout and overstock risk by store and SKU
3. Promotion lift on units and margin
4. YoY / MoM / YTD sales trends
5. Store performance vs peer cohort

## Grain declarations

| Table | Grain | Notes |
| --- | --- | --- |
| `fact_sales` | one row per order line (`order_id` + `line_number`) | Degenerate `order_id` |
| `fact_inventory_snapshot` | one row per store + sku + snapshot_date | Semi-additive `quantity_on_hand` |
| `fact_promotion_sales` | one row per order line + promotion (bridge exploded) | Allocated sales for promo analysis |
| `dim_date` | one row per calendar date | Seeded 2018-01-01 → 2030-12-31 |
| `dim_store` | one current/historical row per store_nk + version | SCD hybrid |
| `dim_product` | one row per product_nk + version | SCD2 |
| `dim_customer` | one row per customer_nk + version | SCD2; PII masked |
| `dim_promotion` | one row per promotion_nk | Type 1 |
| `dim_sales_channel` | one row per channel_code | Static |
| `dim_security_user` | one row per UPN | RLS mapping |
| `bridge_user_region` | user × region_code | Many-to-many RLS |
| `bridge_order_promotion` | order_line × promotion | M2M |

## Dimensions

### dim_date

| Column | Type | Description |
| --- | --- | --- |
| date_key | INT (yyyyMMdd) | Surrogate / smart key |
| date_utc | DATE | Calendar date |
| year, quarter, month, week | INT | Period attributes |
| month_name, day_name | VARCHAR | Sort-by companions |
| is_weekend | BOOLEAN | |
| fiscal_year, fiscal_period | INT | Fiscal calendar (Feb start — A020 revisit) |

Role-playing in semantic model: Order Date, Ship Date, Snapshot Date.

### dim_store

Natural key: `store_nk` (source store_id).
- Type 1: `store_name`, `address_line`, `city`, `postal_code`
- Type 2: `region_code`, `store_type`, `square_footage`
- Unknown member: `store_key = -1`

### dim_product

Natural key: `product_nk` (SKU).
- Type 2: `product_name`, `category`, `subcategory`, `brand`, `unit_of_measure`
- Type 1: `is_active`
- Unknown: `-1`

### dim_customer

Natural key: `customer_nk`.
- Type 2: `customer_segment`, `loyalty_tier`, `region_code`
- Masked at silver: `email_masked`, `phone_masked`; `national_id_token` (HMAC)
- Raw PII never enters gold

### dim_promotion

Natural key: `promotion_nk`. Attributes: name, type, start/end dates, discount_pct.

### dim_sales_channel

Codes: `POS`, `WEB`, `MOBILE`, `MARKETPLACE`.

## Facts

### fact_sales

| Measure | Additivity | Definition |
| --- | --- | --- |
| quantity | additive | Units sold |
| gross_amount_usd | additive | Pre-discount |
| discount_amount_usd | additive | |
| net_amount_usd | additive | gross − discount |
| cost_amount_usd | additive | OLS restricted |
| margin_amount_usd | additive | net − cost; OLS restricted |
| order_count | non-additive (distinct) | Distinct order_id |

Late-arriving dimensions: fact rows land with `*_key = -1` and are repaired by a daily key-resolution job (runbook `RB-LAD-001`).

### fact_inventory_snapshot

| Measure | Additivity |
| --- | --- |
| quantity_on_hand | semi-additive (Last over date) |
| quantity_in_transit | semi-additive (Last) |
| unit_cost_usd | non-additive |

## Surrogate key strategy

`surrogate_key = siphash24(natural_key || '|' || valid_from_iso) mod 2^63` as signed bigint.
Unknown member always `-1`. Documented collision procedure: widen with salt version in config.

## Unknown member

Every dimension includes:

```text
key = -1, nk = 'UNK', label = 'Unknown', is_current = true
```

Facts never drop rows on failed lookups.

## Lineage

Column-to-measure lineage: `docs/lineage/lineage.yaml`.

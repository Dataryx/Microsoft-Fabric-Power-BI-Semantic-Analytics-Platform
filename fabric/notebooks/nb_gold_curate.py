from __future__ import annotations

from datetime import date

import pandas as pd

from sap.lakehouse import Lakehouse, deterministic_surrogate_key
from sap.logging_ops import RunContext
from sap.scd import unknown_member
from sap.transforms import generate_date_dimension


def _lookup_map(df: pd.DataFrame, nk_col: str, key_col: str = "surrogate_key") -> dict:
    if df.empty:
        return {}
    cur = df[df["is_current"]] if "is_current" in df.columns else df
    return {str(r[nk_col]): int(r[key_col]) for _, r in cur.iterrows()}


def _snapshot_known_good(lh: Lakehouse, ctx: RunContext, tables: list[str]) -> None:
    for table in tables:
        if not lh.table_exists("gold", table):
            continue
        lh.execute(
            """
            INSERT INTO ctl.known_good_snapshot AS t
              (layer, table_name, snapshot_id, run_id, created_at_utc)
            VALUES ('gold', ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT (layer, table_name) DO UPDATE SET
              snapshot_id = excluded.snapshot_id,
              run_id = excluded.run_id,
              created_at_utc = excluded.created_at_utc
            """,
            [table, ctx.run_id, ctx.run_id],
        )
        lh.execute(
            f"CREATE OR REPLACE TABLE gold.{table}__known_good AS SELECT * FROM gold.{table}"
        )


def run_gold(lh: Lakehouse, ctx: RunContext) -> None:
    step = ctx.start_step("gold_curate")

    dim_date = generate_date_dimension(date(2018, 1, 1), date(2030, 12, 31))
    lh.write_df("gold", "dim_date", dim_date, mode="overwrite")

    store = lh.conn.execute("SELECT * FROM silver.store").df()
    product = lh.conn.execute("SELECT * FROM silver.product").df()
    customer = lh.conn.execute("SELECT * FROM silver.customer").df()
    promotion = (
        lh.conn.execute("SELECT * FROM silver.promotion").df()
        if lh.table_exists("silver", "promotion")
        else pd.DataFrame()
    )
    sales = lh.conn.execute("SELECT * FROM silver.sales").df()
    inv = (
        lh.conn.execute("SELECT * FROM silver.inventory_snapshot").df()
        if lh.table_exists("silver", "inventory_snapshot")
        else pd.DataFrame()
    )

    dim_store = store.rename(columns={"surrogate_key": "store_key"})
    dim_product = product.rename(columns={"surrogate_key": "product_key"})
    dim_customer = customer.rename(columns={"surrogate_key": "customer_key"})
    if not promotion.empty:
        dim_promotion = promotion.rename(columns={"surrogate_key": "promotion_key"})
    else:
        dim_promotion = pd.DataFrame(
            [unknown_member("promotion_key", {"promotion_nk": "UNK", "promotion_name": "Unknown"})]
        )

    dim_channel = pd.DataFrame(
        [
            {"channel_key": 1, "channel_code": "POS", "channel_name": "Point of Sale"},
            {"channel_key": 2, "channel_code": "WEB", "channel_name": "Web"},
            {"channel_key": 3, "channel_code": "MOBILE", "channel_name": "Mobile"},
            {"channel_key": 4, "channel_code": "MARKETPLACE", "channel_name": "Marketplace"},
            {"channel_key": -1, "channel_code": "UNK", "channel_name": "Unknown"},
        ]
    )

    dim_security_user = pd.DataFrame(
        [
            {"user_key": 1, "user_upn": "exec@contoso.com", "role_name": "Executive"},
            {"user_key": 2, "user_upn": "mgr.west@contoso.com", "role_name": "Regional Manager"},
            {"user_key": 3, "user_upn": "mgr.east@contoso.com", "role_name": "Regional Manager"},
            {"user_key": 4, "user_upn": "associate@contoso.com", "role_name": "Store Associate"},
            {"user_key": 5, "user_upn": "analyst@contoso.com", "role_name": "Analyst"},
        ]
    )
    bridge_user_region = pd.DataFrame(
        [
            {"user_key": 1, "region_code": "NORTHEAST"},
            {"user_key": 1, "region_code": "SOUTHEAST"},
            {"user_key": 1, "region_code": "MIDWEST"},
            {"user_key": 1, "region_code": "WEST"},
            {"user_key": 1, "region_code": "CANADA"},
            {"user_key": 2, "region_code": "WEST"},
            {"user_key": 2, "region_code": "CANADA"},
            {"user_key": 3, "region_code": "NORTHEAST"},
            {"user_key": 3, "region_code": "SOUTHEAST"},
            {"user_key": 5, "region_code": "NORTHEAST"},
            {"user_key": 5, "region_code": "SOUTHEAST"},
            {"user_key": 5, "region_code": "MIDWEST"},
            {"user_key": 5, "region_code": "WEST"},
            {"user_key": 5, "region_code": "CANADA"},
        ]
    )

    store_map = _lookup_map(store, "store_nk")
    product_map = _lookup_map(product, "product_nk")
    customer_map = _lookup_map(customer, "customer_nk")
    promo_map = _lookup_map(promotion, "promotion_nk") if not promotion.empty else {}
    channel_map = {r["channel_code"]: r["channel_key"] for _, r in dim_channel.iterrows()}

    facts = sales.copy()
    facts["store_key"] = facts["store_nk"].map(lambda x: store_map.get(str(x), -1) if pd.notna(x) else -1)
    facts["product_key"] = facts["product_nk"].map(lambda x: product_map.get(str(x), -1) if pd.notna(x) else -1)
    facts["customer_key"] = facts["customer_nk"].map(
        lambda x: customer_map.get(str(x), -1) if pd.notna(x) else -1
    )
    facts["promotion_key"] = facts["promotion_id"].map(
        lambda x: promo_map.get(str(x), -1) if pd.notna(x) else -1
    )
    facts["channel_key"] = facts["channel_code"].map(lambda x: channel_map.get(x, -1))
    facts["order_date_key"] = pd.to_datetime(facts["order_date_utc"], utc=True, errors="coerce").dt.strftime(
        "%Y%m%d"
    )
    facts["order_date_key"] = pd.to_numeric(facts["order_date_key"], errors="coerce").fillna(19000101).astype(int)
    facts["ship_date_key"] = pd.to_datetime(facts["ship_date_utc"], utc=True, errors="coerce").dt.strftime("%Y%m%d")
    facts["ship_date_key"] = pd.to_numeric(facts["ship_date_key"], errors="coerce").fillna(19000101).astype(int)
    facts["sales_key"] = facts.apply(
        lambda r: deterministic_surrogate_key(r["order_id"], r["line_number"]), axis=1
    )

    fact_sales = facts[
        [
            "sales_key",
            "order_id",
            "line_number",
            "store_key",
            "product_key",
            "customer_key",
            "promotion_key",
            "channel_key",
            "order_date_key",
            "ship_date_key",
            "quantity",
            "gross_amount_usd",
            "discount_amount_usd",
            "net_amount_usd",
            "cost_amount_usd",
            "margin_amount_usd",
        ]
    ]

    # Staging then atomic swap into gold
    lh.write_df("stg", "fact_sales", fact_sales, mode="overwrite")
    lh.conn.execute("BEGIN TRANSACTION")
    try:
        lh.conn.execute("CREATE OR REPLACE TABLE gold.fact_sales AS SELECT * FROM stg.fact_sales")
        lh.conn.execute("COMMIT")
    except Exception:
        lh.conn.execute("ROLLBACK")
        raise
    lh.conn.execute(
        f"COPY gold.fact_sales TO '{lh.parquet_path('gold', 'fact_sales').as_posix()}' (FORMAT PARQUET)"
    )

    if not inv.empty:
        inv_f = inv.copy()
        inv_f["store_key"] = inv_f["store_nk"].map(lambda x: store_map.get(str(x), -1))
        inv_f["product_key"] = inv_f["product_nk"].map(lambda x: product_map.get(str(x), -1))
        inv_f["snapshot_date_key"] = pd.to_datetime(inv_f["snapshot_date"]).dt.strftime("%Y%m%d").astype(int)
        inv_f["inventory_key"] = inv_f.apply(
            lambda r: deterministic_surrogate_key(r["store_nk"], r["product_nk"], r["snapshot_date"]),
            axis=1,
        )
        fact_inv = inv_f[
            [
                "inventory_key",
                "store_key",
                "product_key",
                "snapshot_date_key",
                "quantity_on_hand",
                "quantity_in_transit",
                "unit_cost",
            ]
        ]
        lh.write_df("gold", "fact_inventory_snapshot", fact_inv, mode="overwrite")

    bridge = facts[facts["promotion_key"] != -1][["sales_key", "promotion_key"]].drop_duplicates()
    lh.write_df("gold", "bridge_order_promotion", bridge, mode="overwrite")
    lh.write_df("gold", "dim_store", dim_store, mode="overwrite")
    lh.write_df("gold", "dim_product", dim_product, mode="overwrite")
    lh.write_df("gold", "dim_customer", dim_customer, mode="overwrite")
    lh.write_df("gold", "dim_promotion", dim_promotion, mode="overwrite")
    lh.write_df("gold", "dim_sales_channel", dim_channel, mode="overwrite")
    lh.write_df("gold", "dim_security_user", dim_security_user, mode="overwrite")
    lh.write_df("gold", "bridge_user_region", bridge_user_region, mode="overwrite")

    _snapshot_known_good(
        lh,
        ctx,
        [
            "fact_sales",
            "dim_store",
            "dim_product",
            "dim_customer",
            "dim_date",
            "fact_inventory_snapshot",
        ],
    )
    ctx.end_step(step, "succeeded", rows_written=len(fact_sales))
    ctx.log("INFO", "GOLD_OK", "Gold curation complete", {"fact_sales_rows": len(fact_sales)})

from __future__ import annotations

from datetime import UTC, datetime

import pandas as pd

from sap.lakehouse import Lakehouse, mask_email, mask_phone, tokenize_pii
from sap.logging_ops import RunContext
from sap.scd import scd1_upsert, scd2_merge, unknown_member
from sap.transforms import coerce_datetime, convert_currency


def _read_bronze(lh: Lakehouse, table: str) -> pd.DataFrame:
    if not lh.table_exists("bronze", table):
        return pd.DataFrame()
    return lh.conn.execute(f"SELECT * FROM bronze.{table}").df()


def _fx_map(lh: Lakehouse) -> dict[tuple[str, str], float]:
    df = _read_bronze(lh, "br_fx_rates")
    if df.empty:
        return {("USD", "dummy"): 1.0}
    out: dict[tuple[str, str], float] = {}
    for _, r in df.iterrows():
        out[(str(r["rate_date"])[:10], str(r["from_currency"]))] = float(r["rate_to_usd"])
    return out


def transform_stores(lh: Lakehouse, ctx: RunContext) -> int:
    step = ctx.start_step("silver:stores")
    raw = _read_bronze(lh, "br_stores")
    if raw.empty:
        ctx.end_step(step, "succeeded", message="empty")
        return 0
    cols = [
        "store_id",
        "store_name",
        "address_line",
        "city",
        "postal_code",
        "region_code",
        "store_type",
        "square_footage",
    ]
    incoming = raw[cols].drop_duplicates(subset=["store_id"], keep="last").rename(
        columns={"store_id": "store_nk"}
    )
    existing = (
        lh.conn.execute("SELECT * FROM silver.store").df()
        if lh.table_exists("silver", "store")
        else pd.DataFrame()
    )
    # region_code/store_type are Type 2; address Type 1 approximated via scd2 on those attrs
    merged = scd2_merge(
        existing,
        incoming,
        "store_nk",
        ["region_code", "store_type", "square_footage", "store_name", "address_line", "city", "postal_code"],
    )
    unk = unknown_member(
        "surrogate_key",
        {
            "store_nk": "UNK",
            "store_name": "Unknown",
            "address_line": None,
            "city": None,
            "postal_code": None,
            "region_code": "UNK",
            "store_type": "UNK",
            "square_footage": None,
        },
    )
    if existing.empty or -1 not in set(merged.get("surrogate_key", [])):
        merged = pd.concat([pd.DataFrame([unk]), merged], ignore_index=True)
    n = lh.write_df("silver", "store", merged, mode="overwrite")
    ctx.end_step(step, "succeeded", rows_written=n)
    return n


def transform_products(lh: Lakehouse, ctx: RunContext) -> int:
    step = ctx.start_step("silver:products")
    raw = _read_bronze(lh, "br_products")
    if raw.empty:
        ctx.end_step(step, "succeeded", message="empty")
        return 0
    incoming = (
        raw[
            [
                "sku",
                "product_name",
                "category",
                "subcategory",
                "brand",
                "unit_of_measure",
                "unit_cost",
                "list_price",
                "is_active",
            ]
        ]
        .drop_duplicates(subset=["sku"], keep="last")
        .rename(columns={"sku": "product_nk"})
    )
    existing = (
        lh.conn.execute("SELECT * FROM silver.product").df()
        if lh.table_exists("silver", "product")
        else pd.DataFrame()
    )
    merged = scd2_merge(
        existing,
        incoming,
        "product_nk",
        ["product_name", "category", "subcategory", "brand", "unit_of_measure"],
    )
    unk = unknown_member(
        "surrogate_key",
        {
            "product_nk": "UNK",
            "product_name": "Unknown",
            "category": "UNK",
            "subcategory": "UNK",
            "brand": "UNK",
            "unit_of_measure": "EA",
            "unit_cost": 0,
            "list_price": 0,
            "is_active": False,
        },
    )
    if existing.empty:
        merged = pd.concat([pd.DataFrame([unk]), merged], ignore_index=True)
    n = lh.write_df("silver", "product", merged, mode="overwrite")
    ctx.end_step(step, "succeeded", rows_written=n)
    return n


def transform_customers(lh: Lakehouse, ctx: RunContext) -> int:
    step = ctx.start_step("silver:customers")
    raw = _read_bronze(lh, "br_customers")
    if raw.empty:
        ctx.end_step(step, "succeeded", message="empty")
        return 0
    df = raw.drop_duplicates(subset=["customer_id"], keep="last").copy()
    df["email_masked"] = df["email"].map(mask_email)
    df["phone_masked"] = df["phone"].map(mask_phone)
    df["national_id_token"] = df["national_id"].map(tokenize_pii)
    incoming = df[
        [
            "customer_id",
            "email_masked",
            "phone_masked",
            "national_id_token",
            "customer_segment",
            "loyalty_tier",
            "region_code",
        ]
    ].rename(columns={"customer_id": "customer_nk"})
    existing = (
        lh.conn.execute("SELECT * FROM silver.customer").df()
        if lh.table_exists("silver", "customer")
        else pd.DataFrame()
    )
    merged = scd2_merge(
        existing,
        incoming,
        "customer_nk",
        ["customer_segment", "loyalty_tier", "region_code", "email_masked", "phone_masked"],
    )
    unk = unknown_member(
        "surrogate_key",
        {
            "customer_nk": "UNK",
            "email_masked": None,
            "phone_masked": None,
            "national_id_token": None,
            "customer_segment": "UNK",
            "loyalty_tier": "UNK",
            "region_code": "UNK",
        },
    )
    if existing.empty:
        merged = pd.concat([pd.DataFrame([unk]), merged], ignore_index=True)
    n = lh.write_df("silver", "customer", merged, mode="overwrite")
    ctx.end_step(step, "succeeded", rows_written=n)
    return n


def transform_sales(lh: Lakehouse, ctx: RunContext) -> int:
    step = ctx.start_step("silver:sales")
    raw = _read_bronze(lh, "br_order_lines")
    if raw.empty:
        ctx.end_step(step, "succeeded", message="empty")
        return 0

    df = raw.copy()
    df["order_date_parsed"] = coerce_datetime(df["order_date"])
    df["ship_date_parsed"] = coerce_datetime(df["ship_date"])
    df["updated_at_parsed"] = coerce_datetime(df["updated_at_utc"])

    # Deduplicate on business key keeping latest updated_at
    df = df.sort_values("updated_at_parsed").drop_duplicates(
        subset=["order_id", "line_number"], keep="last"
    )

    fx = _fx_map(lh)

    def to_usd(row):
        d = str(row["order_date_parsed"])[:10] if pd.notna(row["order_date_parsed"]) else None
        cur = row.get("currency_code") or "USD"
        rate = fx.get((d, cur), 1.0 if cur == "USD" else None)
        if rate is None:
            rate = 1.0
        return (
            convert_currency(row["gross_amount"], rate),
            convert_currency(row["discount_amount"], rate),
            convert_currency(row["net_amount"], rate),
            convert_currency(row["cost_amount"], rate),
        )

    usd = df.apply(to_usd, axis=1, result_type="expand")
    df["gross_amount_usd"] = usd[0]
    df["discount_amount_usd"] = usd[1]
    df["net_amount_usd"] = usd[2]
    df["cost_amount_usd"] = usd[3]
    df["margin_amount_usd"] = df["net_amount_usd"] - df["cost_amount_usd"]

    out = df[
        [
            "order_id",
            "line_number",
            "store_id",
            "sku",
            "customer_id",
            "order_date_parsed",
            "ship_date_parsed",
            "quantity",
            "gross_amount_usd",
            "discount_amount_usd",
            "net_amount_usd",
            "cost_amount_usd",
            "margin_amount_usd",
            "currency_code",
            "channel_code",
            "promotion_id",
            "updated_at_parsed",
            "_batch_id",
            "_row_hash",
            "_ingested_at_utc",
        ]
    ].rename(
        columns={
            "store_id": "store_nk",
            "sku": "product_nk",
            "customer_id": "customer_nk",
            "order_date_parsed": "order_date_utc",
            "ship_date_parsed": "ship_date_utc",
            "updated_at_parsed": "updated_at_utc",
        }
    )
    n = lh.write_df("silver", "sales", out, mode="overwrite")
    ctx.end_step(step, "succeeded", rows_written=n)
    return n


def transform_inventory(lh: Lakehouse, ctx: RunContext) -> int:
    step = ctx.start_step("silver:inventory")
    raw = _read_bronze(lh, "br_inventory_snapshot")
    if raw.empty:
        ctx.end_step(step, "succeeded", message="empty")
        return 0
    df = raw.drop_duplicates(subset=["store_id", "sku", "snapshot_date"], keep="last").copy()
    df["snapshot_date"] = pd.to_datetime(df["snapshot_date"]).dt.date
    df = df.rename(columns={"store_id": "store_nk", "sku": "product_nk"})
    n = lh.write_df("silver", "inventory_snapshot", df, mode="overwrite")
    ctx.end_step(step, "succeeded", rows_written=n)
    return n


def transform_promotions(lh: Lakehouse, ctx: RunContext) -> int:
    step = ctx.start_step("silver:promotions")
    raw = _read_bronze(lh, "br_promotions")
    if raw.empty:
        ctx.end_step(step, "succeeded", message="empty")
        return 0
    incoming = raw.drop_duplicates(subset=["promotion_id"], keep="last").rename(
        columns={"promotion_id": "promotion_nk"}
    )
    existing = (
        lh.conn.execute("SELECT * FROM silver.promotion").df()
        if lh.table_exists("silver", "promotion")
        else pd.DataFrame()
    )
    merged = scd1_upsert(existing, incoming, "promotion_nk")
    unk = unknown_member(
        "surrogate_key",
        {
            "promotion_nk": "UNK",
            "promotion_name": "Unknown",
            "promotion_type": "UNK",
            "discount_pct": 0,
            "start_date": None,
            "end_date": None,
        },
    )
    if existing.empty:
        merged = pd.concat([pd.DataFrame([unk]), merged], ignore_index=True)
    n = lh.write_df("silver", "promotion", merged, mode="overwrite")
    ctx.end_step(step, "succeeded", rows_written=n)
    return n


def run_silver(lh: Lakehouse, ctx: RunContext | None = None) -> RunContext:
    ctx = ctx or RunContext(lh, trigger="silver")
    if ctx.status != "running":
        ctx.start()
    transform_stores(lh, ctx)
    transform_products(lh, ctx)
    transform_customers(lh, ctx)
    transform_promotions(lh, ctx)
    transform_sales(lh, ctx)
    transform_inventory(lh, ctx)
    return ctx


if __name__ == "__main__":
    from scripts.bootstrap_env import bootstrap

    lake = bootstrap("dev")
    c = RunContext(lake, trigger="silver")
    c.start()
    run_silver(lake, c)
    c.finish("succeeded")
    print("Silver complete")

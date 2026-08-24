#!/usr/bin/env python3
"""Seeded synthetic retail dataset generator.

Exercises edge cases claimed by quality rules: nulls, duplicates, late arrivals,
orphan FKs, out-of-range measures, schema drift files, mixed date formats,
currency inconsistencies, and deliberate count mismatches.
"""

from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timedelta, UTC
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "datasets" / "synthetic"
SEED = 42


def _rng(seed: int = SEED) -> np.random.Generator:
    return np.random.default_rng(seed)


def generate_stores(rng: np.random.Generator, n: int = 20) -> pd.DataFrame:
    regions = ["NORTHEAST", "SOUTHEAST", "MIDWEST", "WEST", "CANADA"]
    types = ["FLAGSHIP", "STANDARD", "OUTLET"]
    rows = []
    for i in range(1, n + 1):
        rows.append(
            {
                "store_id": f"S{i:03d}",
                "store_name": f"Store {i:03d}",
                "address_line": f"{100 + i} Main St",
                "city": f"City{i}",
                "postal_code": f"{10000 + i}",
                "region_code": regions[i % len(regions)],
                "store_type": types[i % len(types)],
                "square_footage": int(rng.integers(5000, 40000)),
                "updated_at_utc": "2024-01-01T00:00:00Z",
            }
        )
    return pd.DataFrame(rows)


def generate_products(rng: np.random.Generator, n: int = 100) -> pd.DataFrame:
    cats = [("Apparel", "Tops"), ("Apparel", "Bottoms"), ("Home", "Kitchen"), ("Electronics", "Audio")]
    brands = ["NorthPeak", "Riverbend", "AtlasCo", "Lumen"]
    rows = []
    for i in range(1, n + 1):
        cat, sub = cats[i % len(cats)]
        rows.append(
            {
                "sku": f"SKU-{i:04d}",
                "product_name": f"Product {i:04d}",
                "category": cat,
                "subcategory": sub,
                "brand": brands[i % len(brands)],
                "unit_of_measure": "EA",
                "unit_cost": round(float(rng.uniform(5, 80)), 2),
                "list_price": round(float(rng.uniform(15, 200)), 2),
                "is_active": True,
                "updated_at_utc": "2024-01-01T00:00:00Z",
            }
        )
    return pd.DataFrame(rows)


def generate_customers(rng: np.random.Generator, n: int = 500) -> pd.DataFrame:
    segments = ["CONSUMER", "PRO", "WHOLESALE"]
    tiers = ["BRONZE", "SILVER", "GOLD"]
    regions = ["NORTHEAST", "SOUTHEAST", "MIDWEST", "WEST", "CANADA"]
    rows = []
    for i in range(1, n + 1):
        rows.append(
            {
                "customer_id": f"C{i:05d}",
                "email": f"user{i}@example.com",
                "phone": f"+1-555-{i:04d}",
                "national_id": f"NID-{i:08d}",
                "customer_segment": segments[i % len(segments)],
                "loyalty_tier": tiers[i % len(tiers)],
                "region_code": regions[i % len(regions)],
                "updated_at_utc": "2024-06-01T00:00:00Z",
            }
        )
    # Edge: null email and phone on a few rows
    for idx in [0, 1, 2]:
        rows[idx]["email"] = None
        rows[idx]["phone"] = None
    return pd.DataFrame(rows)


def generate_promotions() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "promotion_id": "PROMO-10",
                "promotion_name": "10% Off Apparel",
                "promotion_type": "PERCENT",
                "discount_pct": 0.10,
                "start_date": "2024-06-01",
                "end_date": "2024-06-30",
                "updated_at_utc": "2024-05-01T00:00:00Z",
            },
            {
                "promotion_id": "PROMO-BOGO",
                "promotion_name": "BOGO Home",
                "promotion_type": "BOGO",
                "discount_pct": 0.50,
                "start_date": "2024-07-01",
                "end_date": "2024-07-15",
                "updated_at_utc": "2024-06-01T00:00:00Z",
            },
        ]
    )


def generate_fx_rates(start: date, days: int) -> pd.DataFrame:
    rows = []
    for d in range(days):
        dt = start + timedelta(days=d)
        rows.append(
            {
                "rate_date": dt.isoformat(),
                "from_currency": "CAD",
                "rate_to_usd": 0.74,
            }
        )
        rows.append(
            {
                "rate_date": dt.isoformat(),
                "from_currency": "EUR",
                "rate_to_usd": 1.08,
            }
        )
        rows.append(
            {
                "rate_date": dt.isoformat(),
                "from_currency": "USD",
                "rate_to_usd": 1.0,
            }
        )
    return pd.DataFrame(rows)


def generate_order_lines(
    rng: np.random.Generator,
    stores: pd.DataFrame,
    products: pd.DataFrame,
    customers: pd.DataFrame,
    start: date,
    days: int,
    lines_per_day: int = 200,
    inject_defects: bool = True,
) -> pd.DataFrame:
    rows = []
    order_seq = 1000
    for d in range(days):
        dt = start + timedelta(days=d)
        for _ in range(lines_per_day):
            order_seq += 1
            store = stores.iloc[int(rng.integers(0, len(stores)))]
            product = products.iloc[int(rng.integers(0, len(products)))]
            customer = customers.iloc[int(rng.integers(0, len(customers)))]
            qty = int(rng.integers(1, 5))
            currency = "USD" if store["region_code"] != "CANADA" else "CAD"
            unit_price = float(product["list_price"])
            discount = round(unit_price * qty * float(rng.choice([0, 0, 0, 0.1])), 2)
            gross = round(unit_price * qty, 2)
            net = round(gross - discount, 2)
            cost = round(float(product["unit_cost"]) * qty, 2)
            # Mixed date formats deliberately
            if order_seq % 17 == 0:
                order_date = dt.strftime("%m/%d/%Y")
            elif order_seq % 19 == 0:
                order_date = dt.strftime("%Y-%m-%dT12:00:00Z")
            else:
                order_date = dt.isoformat()
            rows.append(
                {
                    "order_id": f"ORD-{order_seq}",
                    "line_number": 1,
                    "store_id": store["store_id"],
                    "sku": product["sku"],
                    "customer_id": customer["customer_id"],
                    "order_date": order_date,
                    "ship_date": (dt + timedelta(days=int(rng.integers(0, 5)))).isoformat(),
                    "quantity": qty,
                    "gross_amount": gross,
                    "discount_amount": discount,
                    "net_amount": net,
                    "cost_amount": cost,
                    "currency_code": currency,
                    "channel_code": rng.choice(["POS", "WEB", "MOBILE"]),
                    "promotion_id": rng.choice([None, None, "PROMO-10", "PROMO-BOGO"]),
                    "updated_at_utc": datetime(dt.year, dt.month, dt.day, 12, 0, tzinfo=UTC).isoformat(),
                }
            )

    df = pd.DataFrame(rows)
    if not inject_defects:
        return df

    # Duplicate business key
    dup = df.iloc[10].copy()
    df = pd.concat([df, pd.DataFrame([dup])], ignore_index=True)

    # Null required field
    df.loc[20, "sku"] = None

    # Orphan store FK
    df.loc[30, "store_id"] = "S999"

    # Out of range quantity
    df.loc[40, "quantity"] = -5

    # Business rule break: net != gross - discount
    df.loc[50, "net_amount"] = float(df.loc[50, "gross_amount"]) + 99

    # Late-arriving record (old order_date, new updated_at)
    late = df.iloc[60].copy()
    late["order_id"] = "ORD-LATE-001"
    late["order_date"] = (start - timedelta(days=30)).isoformat()
    late["updated_at_utc"] = datetime.now(UTC).isoformat()
    df = pd.concat([df, pd.DataFrame([late])], ignore_index=True)

    # Ship before order
    df.loc[70, "ship_date"] = (start - timedelta(days=2)).isoformat()
    df.loc[70, "order_date"] = start.isoformat()

    return df


def generate_inventory(
    rng: np.random.Generator,
    stores: pd.DataFrame,
    products: pd.DataFrame,
    snapshot: date,
) -> pd.DataFrame:
    rows = []
    for _, store in stores.iterrows():
        sample = products.sample(n=min(40, len(products)), random_state=int(rng.integers(0, 1e6)))
        for _, product in sample.iterrows():
            rows.append(
                {
                    "store_id": store["store_id"],
                    "sku": product["sku"],
                    "snapshot_date": snapshot.isoformat(),
                    "quantity_on_hand": int(rng.integers(0, 200)),
                    "quantity_in_transit": int(rng.integers(0, 30)),
                    "unit_cost": product["unit_cost"],
                }
            )
    return pd.DataFrame(rows)


def write_control_totals(order_lines: pd.DataFrame, out_dir: Path) -> None:
    """Source-system control totals for reconciliation (excludes known defect rows)."""
    clean = order_lines[
        order_lines["sku"].notna()
        & (order_lines["quantity"] > 0)
        & ~order_lines["order_id"].eq("ORD-LATE-001")
    ].drop_duplicates(subset=["order_id", "line_number"])
    totals = {
        "row_count": int(len(clean)),
        "sum_net_amount": float(clean["net_amount"].sum()),
        "sum_quantity": int(clean["quantity"].sum()),
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "note": "Deliberately excludes injected defect rows; variance expected if defects not quarantined",
    }
    (out_dir / "control_totals.json").write_text(json.dumps(totals, indent=2), encoding="utf-8")


def generate_schema_drift_sample(out_dir: Path) -> None:
    """Extra file with renamed/retyped column to exercise schema conformance."""
    path = out_dir / "pos" / "order_lines_schema_drift.csv"
    df = pd.DataFrame(
        [
            {
                "order_id": "ORD-DRIFT",
                "line_number": 1,
                "store_id": "S001",
                "product_sku": "SKU-0001",  # renamed from sku
                "customer_id": "C00001",
                "order_date": "2024-06-01",
                "ship_date": "2024-06-02",
                "quantity": "three",  # retyped
                "gross_amount": 10,
                "discount_amount": 0,
                "net_amount": 10,
                "cost_amount": 4,
                "currency_code": "USD",
                "channel_code": "POS",
                "promotion_id": None,
                "updated_at_utc": "2024-06-01T00:00:00Z",
                "extra_column": "drift",
            }
        ]
    )
    df.to_csv(path, index=False)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--lines-per-day", type=int, default=200)
    parser.add_argument("--start", default="2024-06-01")
    parser.add_argument("--clean", action="store_true", help="Omit injected defects")
    args = parser.parse_args()

    rng = _rng(args.seed)
    out = args.out
    for sub in ["pos", "erp", "crm", "mkt", "treasury"]:
        (out / sub).mkdir(parents=True, exist_ok=True)

    start = date.fromisoformat(args.start)
    stores = generate_stores(rng)
    products = generate_products(rng)
    customers = generate_customers(rng)
    promotions = generate_promotions()
    fx = generate_fx_rates(start, args.days + 5)
    orders = generate_order_lines(
        rng,
        stores,
        products,
        customers,
        start,
        args.days,
        args.lines_per_day,
        inject_defects=not args.clean,
    )
    inventory = generate_inventory(rng, stores, products, start + timedelta(days=args.days - 1))

    stores.to_csv(out / "erp" / "stores_20240601.csv", index=False)
    products.to_csv(out / "erp" / "products_20240601.csv", index=False)
    customers.to_csv(out / "crm" / "customers_20240601.csv", index=False)
    promotions.to_csv(out / "mkt" / "promotions_20240601.csv", index=False)
    fx.to_csv(out / "treasury" / "fx_rates_20240601.csv", index=False)
    orders.to_csv(out / "pos" / "order_lines_20240601.csv", index=False)
    inventory.to_csv(
        out / "erp" / f"inventory_{(start + timedelta(days=args.days - 1)).strftime('%Y%m%d')}.csv",
        index=False,
    )
    write_control_totals(orders, out)
    if not args.clean:
        generate_schema_drift_sample(out)

    meta = {
        "seed": args.seed,
        "start": args.start,
        "days": args.days,
        "lines_per_day": args.lines_per_day,
        "inject_defects": not args.clean,
        "order_lines": len(orders),
    }
    (out / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Wrote synthetic dataset to {out} ({len(orders)} order lines)")


if __name__ == "__main__":
    main()

from sap.config import load_config
from sap.lakehouse import deterministic_surrogate_key, row_hash
from sap.scd import scd2_merge
from sap.lakehouse import mask_email
from sap.transforms import generate_date_dimension
import pandas as pd
from datetime import date, datetime, UTC


def test_load_dev_config():
    cfg = load_config("dev")
    assert cfg.environment == "dev"
    assert cfg.quality.published_sla.completeness_pct == 99.5


def test_surrogate_key_stable():
    a = deterministic_surrogate_key("SKU-1", "2024-01-01T00:00:00+00:00")
    b = deterministic_surrogate_key("SKU-1", "2024-01-01T00:00:00+00:00")
    assert a == b
    assert a != -1
    assert a > 0


def test_row_hash_insensitive_to_key_order():
    h1 = row_hash({"a": 1, "b": 2})
    h2 = row_hash({"b": 2, "a": 1})
    assert h1 == h2


def test_scd2_idempotent():
    incoming = pd.DataFrame(
        [{"product_nk": "P1", "product_name": "Widget", "category": "A"}]
    )
    v1 = scd2_merge(pd.DataFrame(), incoming, "product_nk", ["product_name", "category"])
    v2 = scd2_merge(v1, incoming, "product_nk", ["product_name", "category"])
    assert len(v2[v2["is_current"]]) == 1
    assert len(v2) == 1


def test_scd2_tracks_change():
    incoming = pd.DataFrame(
        [{"product_nk": "P1", "product_name": "Widget", "category": "A"}]
    )
    v1 = scd2_merge(pd.DataFrame(), incoming, "product_nk", ["product_name", "category"])
    changed = pd.DataFrame(
        [{"product_nk": "P1", "product_name": "Widget X", "category": "A"}]
    )
    v2 = scd2_merge(v1, changed, "product_nk", ["product_name", "category"])
    assert len(v2) == 2
    assert v2["is_current"].sum() == 1


def test_date_dimension_range():
    df = generate_date_dimension(date(2024, 1, 1), date(2024, 1, 3))
    assert len(df) == 3
    assert df.iloc[0]["date_key"] == 20240101


def test_mask_email():
    assert mask_email("alice@example.com") == "a***@example.com"

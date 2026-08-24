from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pandas as pd

from sap.lakehouse import deterministic_surrogate_key


def scd2_merge(
    existing: pd.DataFrame,
    incoming: pd.DataFrame,
    natural_key: str,
    track_cols: list[str],
    as_of: datetime | None = None,
) -> pd.DataFrame:
    """
    Idempotent Type-2 merge.
    Incoming rows that match current version on track_cols are no-ops.
    Changes close current version and insert a new current row.
    """
    as_of = as_of or datetime.now(UTC)
    if existing is None or existing.empty:
        out = incoming.copy()
        out["valid_from_utc"] = as_of
        out["valid_to_utc"] = pd.Timestamp("9999-12-31", tz="UTC")
        out["is_current"] = True
        out["surrogate_key"] = out.apply(
            lambda r: deterministic_surrogate_key(r[natural_key], as_of.isoformat()),
            axis=1,
        )
        return out

    current = existing[existing["is_current"]].copy()
    history = existing[~existing["is_current"]].copy()
    current_by_nk = current.set_index(natural_key, drop=False)

    new_rows: list[dict[str, Any]] = []
    closed_nks: list[Any] = []

    for _, row in incoming.iterrows():
        nk = row[natural_key]
        if nk not in current_by_nk.index:
            rec = row.to_dict()
            rec["valid_from_utc"] = as_of
            rec["valid_to_utc"] = pd.Timestamp("9999-12-31", tz="UTC")
            rec["is_current"] = True
            rec["surrogate_key"] = deterministic_surrogate_key(nk, as_of.isoformat())
            new_rows.append(rec)
            continue
        cur = current_by_nk.loc[nk]
        if isinstance(cur, pd.DataFrame):
            cur = cur.iloc[0]
        changed = any(str(cur.get(c)) != str(row.get(c)) for c in track_cols)
        if not changed:
            continue
        closed_nks.append(nk)
        rec = row.to_dict()
        rec["valid_from_utc"] = as_of
        rec["valid_to_utc"] = pd.Timestamp("9999-12-31", tz="UTC")
        rec["is_current"] = True
        rec["surrogate_key"] = deterministic_surrogate_key(nk, as_of.isoformat())
        new_rows.append(rec)

    if closed_nks:
        mask = current[natural_key].isin(closed_nks)
        current.loc[mask, "is_current"] = False
        current.loc[mask, "valid_to_utc"] = as_of

    frames = [history, current]
    if new_rows:
        frames.append(pd.DataFrame(new_rows))
    return pd.concat(frames, ignore_index=True)


def scd1_upsert(
    existing: pd.DataFrame,
    incoming: pd.DataFrame,
    natural_key: str,
    as_of: datetime | None = None,
) -> pd.DataFrame:
    as_of = as_of or datetime.now(UTC)
    if existing is None or existing.empty:
        out = incoming.copy()
        out["valid_from_utc"] = as_of
        out["valid_to_utc"] = pd.Timestamp("9999-12-31", tz="UTC")
        out["is_current"] = True
        out["surrogate_key"] = out[natural_key].map(
            lambda nk: deterministic_surrogate_key(nk, "scd1")
        )
        return out
    base = existing.set_index(natural_key, drop=False)
    for _, row in incoming.iterrows():
        nk = row[natural_key]
        rec = row.to_dict()
        if nk in base.index:
            for k, v in rec.items():
                base.at[nk, k] = v
            base.at[nk, "is_current"] = True
        else:
            rec["valid_from_utc"] = as_of
            rec["valid_to_utc"] = pd.Timestamp("9999-12-31", tz="UTC")
            rec["is_current"] = True
            rec["surrogate_key"] = deterministic_surrogate_key(nk, "scd1")
            base.loc[nk] = rec
    return base.reset_index(drop=True)


def unknown_member(key_name: str, label_cols: dict[str, Any]) -> dict[str, Any]:
    row = {
        key_name: -1,
        "valid_from_utc": pd.Timestamp("1900-01-01", tz="UTC"),
        "valid_to_utc": pd.Timestamp("9999-12-31", tz="UTC"),
        "is_current": True,
    }
    row.update(label_cols)
    return row

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Iterator

import pandas as pd


def generate_date_dimension(start: date, end: date) -> pd.DataFrame:
    rows = []
    current = start
    while current <= end:
        iso = current.isocalendar()
        fiscal_year = current.year if current.month >= 2 else current.year - 1
        fiscal_period = current.month - 1 if current.month >= 2 else 12
        rows.append(
            {
                "date_key": int(current.strftime("%Y%m%d")),
                "date_utc": current,
                "year": current.year,
                "quarter": (current.month - 1) // 3 + 1,
                "month": current.month,
                "month_name": current.strftime("%B"),
                "month_sort": current.month,
                "day": current.day,
                "day_name": current.strftime("%A"),
                "day_sort": current.isoweekday(),
                "week": iso.week,
                "is_weekend": current.isoweekday() >= 6,
                "fiscal_year": fiscal_year,
                "fiscal_period": fiscal_period,
            }
        )
        current += timedelta(days=1)
    return pd.DataFrame(rows)


def coerce_datetime(series: pd.Series) -> pd.Series:
    """Parse mixed date formats into UTC-aware timestamps where possible."""
    return pd.to_datetime(series, utc=True, format="mixed", errors="coerce")


def convert_currency(amount: float, rate_to_usd: float) -> float:
    if amount is None or rate_to_usd is None:
        return None  # type: ignore[return-value]
    return float(amount) * float(rate_to_usd)


def daterange(start: datetime, end: datetime) -> Iterator[datetime]:
    cur = start
    while cur <= end:
        yield cur
        cur += timedelta(days=1)

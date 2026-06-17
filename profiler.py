"""
profiler.py — inspect an uploaded dataset BEFORE validation.

Produces the dataset's shape (rows, nulls, distinct counts) and a best-guess
column mapping. This feeds both the column-confirmation UI and the recommender.
"""
import re

import pandas as pd

import rules as R


def _norm(text: str) -> str:
    """Lower-case and strip non-alphanumerics for fuzzy header matching."""
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def auto_detect_columns(df: pd.DataFrame) -> dict:
    """Map each logical role -> an actual column name (or None) using synonyms."""
    norm_to_actual = {_norm(c): c for c in df.columns}
    mapping = {}
    for role, synonyms in R.COLUMN_SYNONYMS.items():
        found = None
        # 1) exact normalized match
        for syn in synonyms:
            if _norm(syn) in norm_to_actual:
                found = norm_to_actual[_norm(syn)]
                break
        # 2) substring match (e.g. header "customer_phone" contains "phone")
        if not found:
            for norm_col, actual in norm_to_actual.items():
                if any(_norm(syn) in norm_col for syn in synonyms):
                    found = actual
                    break
        mapping[role] = found
    return mapping


def profile_dataframe(df: pd.DataFrame) -> dict:
    """Return a profile dict describing the dataset's shape and detected columns."""
    column_map = auto_detect_columns(df)

    null_rates = {
        col: round(float(df[col].isna().mean() + (df[col].astype(str).str.strip() == "").mean()), 3)
        for col in df.columns
    }

    def distinct(role):
        col = column_map.get(role)
        if col and col in df.columns:
            return int(df[col].astype(str).str.strip().nunique())
        return 0

    return {
        "n_rows": int(len(df)),
        "n_cols": int(df.shape[1]),
        "columns": list(df.columns),
        "null_rates": null_rates,
        "column_map": column_map,
        "distinct_countries": distinct("country"),
        "distinct_payment_modes": distinct("payment_mode"),
    }

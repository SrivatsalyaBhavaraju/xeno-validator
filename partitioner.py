"""
partitioner.py — apply a semantic split, then size-cap each group.

This is the correct composition the brief implies: group rows by MEANING
(country / payment / status), then cap each group at chunk_size rows so every
output file stays "manageable". Returns a single ZIP of all resulting CSVs.
"""
import io
import re
import zipfile

import pandas as pd

INTERNAL_COLS = ["validation_status", "validation_errors"]


def _safe(name: str) -> str:
    """Make a value safe for a file name."""
    s = re.sub(r"[^A-Za-z0-9]+", "_", str(name).strip().lower())
    return s.strip("_") or "unknown"


def _add_group(zf, df, group_name, chunk_size):
    """Write one group's rows into the zip, size-capped into part files."""
    if chunk_size < 1:
        chunk_size = 1
    n_chunks = max(1, (len(df) + chunk_size - 1) // chunk_size)
    for i in range(n_chunks):
        part = df.iloc[i * chunk_size:(i + 1) * chunk_size]
        if part.empty:
            continue
        fname = f"{_safe(group_name)}_part{i + 1:03d}.csv"
        zf.writestr(fname, part.to_csv(index=False))


def partition_and_zip(annotated: pd.DataFrame, strategy: str, chunk_size: int, config: dict) -> bytes:
    """
    strategy: 'validation_status' | 'country' | 'payment_mode' | 'size'
    Semantic strategies operate on the cleaned (valid) rows, except
    'validation_status', which deliberately separates valid from invalid.
    """
    cmap = config["column_map"]
    valid = annotated[annotated["validation_status"] == "Valid"].drop(columns=INTERNAL_COLS, errors="ignore")
    invalid = annotated[annotated["validation_status"] == "Invalid"].drop(columns=["validation_status"], errors="ignore")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        if strategy == "validation_status":
            if not valid.empty:
                _add_group(zf, valid, "valid", chunk_size)
            if not invalid.empty:
                _add_group(zf, invalid, "invalid", chunk_size)

        elif strategy in ("country", "payment_mode"):
            role_col = cmap.get(strategy)
            if role_col and role_col in valid.columns:
                for group_val, group_df in valid.groupby(valid[role_col].astype(str).str.strip()):
                    _add_group(zf, group_df, group_val, chunk_size)
            else:  # column missing -> fall back to size
                _add_group(zf, valid, "chunk", chunk_size)

        else:  # 'size'
            _add_group(zf, valid, "chunk", chunk_size)

    buffer.seek(0)
    return buffer.getvalue()

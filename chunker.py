"""
chunker.py — split large outputs into smaller CSV files, returned as one ZIP.
"""
import io
import zipfile

import pandas as pd


def split_to_zip(df: pd.DataFrame, chunk_size: int, base_name: str = "chunk") -> bytes:
    """Split df into chunk_size-row CSVs and pack them into a ZIP (returned as bytes)."""
    if chunk_size < 1:
        chunk_size = 1
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        n_chunks = (len(df) + chunk_size - 1) // chunk_size
        for i in range(n_chunks):
            part = df.iloc[i * chunk_size:(i + 1) * chunk_size]
            zf.writestr(f"{base_name}_{i + 1:03d}.csv", part.to_csv(index=False))
    buffer.seek(0)
    return buffer.getvalue()

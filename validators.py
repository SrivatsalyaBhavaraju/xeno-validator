"""
validators.py — the validation engine.

Each validator returns (is_valid, detail). validate_dataframe() runs them across a
whole dataset and returns an annotated copy plus a summary.
"""
import re
from datetime import datetime

import pandas as pd
import phonenumbers

import rules as R


# ---------- helpers ----------

def resolve_iso(country: str):
    """Map a country name or code to an ISO alpha-2 code, or None if unknown."""
    if country is None:
        return None
    key = str(country).strip().lower()
    if key in R.COUNTRY_NAME_TO_ISO:
        return R.COUNTRY_NAME_TO_ISO[key]
    if len(key) == 2 and key.upper() in R.DEFAULT_COUNTRY_PHONE_RULES:
        return key.upper()
    return None


def _present(v):
    """True if a value is actually populated (not None/NaN/empty/'nan')."""
    if v is None:
        return False
    try:
        if pd.isna(v):
            return False
    except (TypeError, ValueError):
        pass
    return str(v).strip() != "" and str(v).strip().lower() != "nan"


def _library_valid(raw: str, region):
    """phonenumbers fallback: True if the library considers the number valid."""
    try:
        parsed = phonenumbers.parse(raw, region)
        return phonenumbers.is_valid_number(parsed)
    except Exception:
        return False


# ---------- field validators ----------

def validate_phone(raw, country, phone_rules):
    """
    Config rules first, library fallback second.
      1. Resolve the country to an ISO code.
      2. If a configured digit-rule exists, check the stripped national digit count.
      3. If the config check fails OR no rule exists, fall back to phonenumbers.
    """
    if raw is None or str(raw).strip() == "":
        return False, "phone: missing"

    raw = str(raw).strip()
    digits = re.sub(r"\D", "", raw)
    iso = resolve_iso(country)

    if iso and iso in phone_rules:
        if len(digits) in phone_rules[iso]:
            return True, ""
        # config failed — give the library a chance (handles +CC, spacing, etc.)
        if _library_valid(raw, iso):
            return True, ""
        allowed = "/".join(str(d) for d in phone_rules[iso])
        return False, f"phone: expected {allowed} digits for {iso}, got {len(digits)}"

    # No configured rule for this country -> rely on the library
    if iso and _library_valid(raw, iso):
        return True, ""
    if raw.startswith("+") and _library_valid(raw, None):
        return True, ""
    return False, f"phone: no rule for '{country}' and library could not validate"


def validate_datetime(value, formats):
    """Strict: valid only if the value matches one accepted format. Returns ISO if valid."""
    if value is None or str(value).strip() == "":
        return False, None, "datetime: missing"
    s = str(value).strip()
    for fmt in formats:
        try:
            dt = datetime.strptime(s, fmt)
            return True, dt.strftime("%Y-%m-%d %H:%M:%S"), ""
        except ValueError:
            continue
    return False, None, f"datetime: '{s}' does not match accepted formats"


def validate_amount(value):
    try:
        amt = float(str(value).replace(",", "").strip())
    except (ValueError, AttributeError):
        return False, "amount: not numeric"
    if amt <= 0:
        return False, "amount: must be greater than 0"
    return True, ""


def validate_payment_mode(value, allowed):
    if value is None or str(value).strip() == "":
        return False, "payment_mode: missing"
    if str(value).strip().lower() not in allowed:
        return False, f"payment_mode: '{value}' not in allowed list"
    return True, ""


# ---------- dataframe-level orchestrator ----------

def validate_dataframe(df: pd.DataFrame, config: dict):
    """
    config keys: column_map, phone_rules, datetime_formats, required_columns,
                 allowed_payment_modes.
    Returns (annotated_df, summary_dict).
    """
    cmap = config["column_map"]
    phone_rules = config["phone_rules"]
    dt_formats = config["datetime_formats"]
    required = config["required_columns"]
    pay_modes = {m.lower() for m in config["allowed_payment_modes"]}

    df = df.copy()
    statuses, all_errors = [], []

    # Duplicate detection on the order-id column (if mapped and present).
    id_col = cmap.get("order_id")
    dup_mask = (
        df[id_col].duplicated(keep="first")
        if id_col in df.columns else pd.Series(False, index=df.index)
    )

    for idx, row in df.iterrows():
        errors = []

        # 1) Required fields present
        for role in required:
            col = cmap.get(role, role)
            if col not in df.columns or pd.isna(row.get(col)) or str(row.get(col)).strip() == "":
                errors.append(f"required: '{role}' is empty")

        # 2) Phone (config + library fallback)
        p_col, c_col = cmap.get("phone"), cmap.get("country")
        if p_col in df.columns and _present(row.get(p_col)):
            ok, detail = validate_phone(row.get(p_col), row.get(c_col), phone_rules)
            if not ok:
                errors.append(detail)

        # 3) Datetime (strict format match)
        d_col = cmap.get("datetime")
        if d_col in df.columns and _present(row.get(d_col)):
            ok, _, detail = validate_datetime(row.get(d_col), dt_formats)
            if not ok:
                errors.append(detail)

        # 4) Amount numeric & positive
        a_col = cmap.get("amount")
        if a_col in df.columns and _present(row.get(a_col)):
            ok, detail = validate_amount(row.get(a_col))
            if not ok:
                errors.append(detail)

        # 5) Payment mode allowed
        pm_col = cmap.get("payment_mode")
        if pm_col in df.columns and _present(row.get(pm_col)):
            ok, detail = validate_payment_mode(row.get(pm_col), pay_modes)
            if not ok:
                errors.append(detail)

        # 6) Duplicate order id
        if dup_mask.loc[idx]:
            errors.append("integrity: duplicate order_id")

        statuses.append("Valid" if not errors else "Invalid")
        all_errors.append("; ".join(errors))

    df["validation_status"] = statuses
    df["validation_errors"] = all_errors

    # Build the summary
    err_counts = {}
    for e in all_errors:
        for part in [x.strip() for x in e.split(";") if x.strip()]:
            key = part.split(":")[0]
            err_counts[key] = err_counts.get(key, 0) + 1

    summary = {
        "total_rows": int(len(df)),
        "valid_rows": int((df["validation_status"] == "Valid").sum()),
        "invalid_rows": int((df["validation_status"] == "Invalid").sum()),
        "error_breakdown": dict(sorted(err_counts.items(), key=lambda x: -x[1])),
    }
    return df, summary


def build_cleaned(df_annotated: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Return only valid rows, with normalized datetime and lower-cased payment mode."""
    cmap = config["column_map"]
    clean = df_annotated[df_annotated["validation_status"] == "Valid"].copy()

    d_col = cmap.get("datetime")
    if d_col in clean.columns:
        clean[d_col] = clean[d_col].apply(
            lambda v: validate_datetime(v, config["datetime_formats"])[1]
        )
    pm_col = cmap.get("payment_mode")
    if pm_col in clean.columns:
        clean[pm_col] = clean[pm_col].astype(str).str.strip().str.lower()

    return clean.drop(columns=["validation_status", "validation_errors"])

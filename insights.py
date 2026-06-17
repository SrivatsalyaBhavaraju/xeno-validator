"""
insights.py — turn validation results into operational intelligence.

Everything here is deterministic statistics over the validated dataframe.
build_summary_text() produces the human-readable "AI-style" read-out from those
numbers (no model involved — the optional LLM layer only rephrases this later).
"""
import pandas as pd


# Maps an error-category keyword to a recommended corrective action.
ACTION_FOR_CATEGORY = {
    "phone": "Standardize phone numbers to each country's expected digit length and strip country prefixes.",
    "datetime": "Convert all dates to a single accepted format (e.g. YYYY-MM-DD HH:MM:SS).",
    "payment_mode": "Map payment values to the allowed set or extend the allowed-modes config.",
    "amount": "Investigate non-numeric or non-positive amounts before loading.",
    "required": "Backfill or drop rows that are missing mandatory fields.",
    "integrity": "De-duplicate records sharing the same order_id.",
}


def compute_insights(annotated: pd.DataFrame, config: dict) -> dict:
    """Compute error breakdown, per-country errors, top cause, and actions."""
    total = int(len(annotated))
    invalid_df = annotated[annotated["validation_status"] == "Invalid"]
    invalid = int(len(invalid_df))
    valid = total - invalid

    # error breakdown by category (a row can contribute several categories)
    cat_counts = {}
    for err in invalid_df["validation_errors"]:
        for part in [p.strip() for p in str(err).split(";") if p.strip()]:
            cat = part.split(":")[0]
            cat_counts[cat] = cat_counts.get(cat, 0) + 1
    cat_counts = dict(sorted(cat_counts.items(), key=lambda x: -x[1]))

    # errors by country (invalid rows per country)
    country_col = config["column_map"].get("country")
    errors_by_country = {}
    if country_col and country_col in invalid_df.columns:
        errors_by_country = (
            invalid_df[country_col].astype(str).str.strip().value_counts().to_dict()
        )
        errors_by_country = {k: int(v) for k, v in errors_by_country.items()}

    top_cause = next(iter(cat_counts), None)

    actions = [ACTION_FOR_CATEGORY[c] for c in cat_counts if c in ACTION_FOR_CATEGORY]

    return {
        "total_rows": total,
        "valid_rows": valid,
        "invalid_rows": invalid,
        "invalid_ratio": round(invalid / total, 3) if total else 0.0,
        "error_breakdown": cat_counts,
        "errors_by_country": errors_by_country,
        "top_cause": top_cause,
        "recommended_actions": actions,
    }


def build_summary_text(ins: dict) -> str:
    """Deterministic natural-language read-out built from the statistics."""
    if ins["total_rows"] == 0:
        return "No rows were found in the uploaded file."

    if ins["invalid_rows"] == 0:
        return (
            f"All {ins['total_rows']} rows passed validation. "
            "The dataset is clean and ready for processing."
        )

    pct = round(ins["invalid_ratio"] * 100, 1)
    lines = [
        f"Validation completed on {ins['total_rows']} rows: "
        f"{ins['valid_rows']} valid, {ins['invalid_rows']} invalid ({pct}%).",
    ]

    if ins["top_cause"]:
        top_n = ins["error_breakdown"][ins["top_cause"]]
        lines.append(
            f"The most common issue is '{ins['top_cause']}' "
            f"({top_n} occurrences), which accounts for the largest share of failures."
        )

    if ins["errors_by_country"]:
        worst_country, worst_n = max(ins["errors_by_country"].items(), key=lambda x: x[1])
        lines.append(
            f"Errors are concentrated in {worst_country} "
            f"({worst_n} invalid rows)."
        )

    if ins["recommended_actions"]:
        actions = " ".join(f"{i}. {a}" for i, a in enumerate(ins["recommended_actions"], 1))
        lines.append("Recommended actions: " + actions)

    return "\n".join(lines)

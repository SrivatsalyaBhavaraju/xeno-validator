"""
recommender.py — the Smart Chunking Recommendation Engine.

A transparent decision tree over the dataset profile + validation insights.
It only RECOMMENDS; the user can always override in the UI. Thresholds are
explicit and tunable so the recommendation can be defended, not hand-waved.
"""

# Tunable thresholds (kept here so they are easy to find and justify).
INVALID_RATIO_THRESHOLD = 0.20   # >= 20% invalid -> separate good/bad rows
COUNTRY_MIN, COUNTRY_MAX = 2, 8   # a sensible number of country files
PAYMENT_MAX = 6                   # payment-mode files stay manageable


def recommend_chunking(profile: dict, insights: dict) -> dict:
    """Return {strategy, reason, signals} for how to split the output."""
    invalid_ratio = insights.get("invalid_ratio", 0.0)
    countries = profile.get("distinct_countries", 0)
    payments = profile.get("distinct_payment_modes", 0)

    signals = {
        "invalid_ratio": invalid_ratio,
        "distinct_countries": countries,
        "distinct_payment_modes": payments,
    }

    # Rule 1: a lot of bad data -> let ops focus on the invalid rows.
    if invalid_ratio >= INVALID_RATIO_THRESHOLD:
        return {
            "strategy": "validation_status",
            "reason": (
                f"{round(invalid_ratio * 100, 1)}% of rows are invalid, so splitting into "
                "valid and invalid files lets the operations team focus on problem records."
            ),
            "signals": signals,
        }

    # Rule 2: a handful of countries -> regional files are useful.
    if COUNTRY_MIN <= countries <= COUNTRY_MAX:
        return {
            "strategy": "country",
            "reason": (
                f"The dataset spans {countries} countries, a manageable number, so splitting "
                "by country lets regional teams process their own data."
            ),
            "signals": signals,
        }

    # Rule 3: too many countries but few payment modes -> split by payment.
    if countries > COUNTRY_MAX and payments <= PAYMENT_MAX:
        return {
            "strategy": "payment_mode",
            "reason": (
                f"There are {countries} countries (too many for country files) but only "
                f"{payments} payment modes, so splitting by payment mode avoids fragmentation."
            ),
            "signals": signals,
        }

    # Default: nothing semantic stands out -> plain size-based chunks.
    return {
        "strategy": "size",
        "reason": (
            "No dominant grouping was detected, so the output is split into equal "
            "size-based chunks for manageable handling."
        ),
        "signals": signals,
    }

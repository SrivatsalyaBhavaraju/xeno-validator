"""
app.py — Transaction Data Validation & Processing Platform (Streamlit UI).

Wires the deterministic engines into a guided, tabbed workflow:
    Preview & Columns -> Validate -> Insights -> Export

Streamlit re-runs this whole script on every interaction, so all heavy results
(the uploaded dataframe, validation output) are kept in st.session_state and
computed only on explicit button clicks — never silently re-run.
"""
import pandas as pd
import streamlit as st

import rules as R
import profiler as P
import validators as V
import insights as I
import recommender as Rec
import partitioner as Part

st.set_page_config(page_title="Transaction Data Validator", layout="wide")

STRATEGY_LABELS = {
    "validation_status": "Split by validation status (valid / invalid)",
    "country": "Split by country",
    "payment_mode": "Split by payment mode",
    "size": "Size-based chunks only",
}


# ----------------------------------------------------------------------
# Sidebar: editable configuration (this is the "configurable country codes")
# ----------------------------------------------------------------------
def sidebar_config():
    with st.sidebar:
        st.header("⚙️ Configuration")
        st.caption("Country phone rules — editable. ISO code → accepted digit length(s).")
        base = pd.DataFrame(
            [{"country": k, "digits": ",".join(map(str, v))}
             for k, v in R.DEFAULT_COUNTRY_PHONE_RULES.items()]
        )
        edited = st.data_editor(
            base, num_rows="dynamic", key="rules_editor",
            column_config={
                "country": st.column_config.TextColumn("ISO code"),
                "digits": st.column_config.TextColumn("Allowed digits (comma-sep)"),
            },
        )
        phone_rules = {}
        for _, row in edited.iterrows():
            code = str(row["country"]).strip().upper()
            try:
                lens = [int(x) for x in str(row["digits"]).split(",") if str(x).strip()]
            except ValueError:
                lens = []
            if code and lens:
                phone_rules[code] = lens
        st.session_state.phone_rules = phone_rules

        st.divider()
        st.session_state.chunk_size = st.number_input(
            "Rows per output file", min_value=50, max_value=5000, value=500, step=50
        )


def build_config(column_map: dict) -> dict:
    cmap = {k: (v if v and v != "(none)" else None) for k, v in column_map.items()}
    required = [r for r in R.REQUIRED_COLUMNS if cmap.get(r)]
    return {
        "column_map": cmap,
        "phone_rules": st.session_state.get("phone_rules", R.DEFAULT_COUNTRY_PHONE_RULES),
        "datetime_formats": R.ALLOWED_DATETIME_FORMATS,
        "required_columns": required,
        "allowed_payment_modes": R.ALLOWED_PAYMENT_MODES,
    }


# ----------------------------------------------------------------------
# Header + uploader
# ----------------------------------------------------------------------
sidebar_config()
st.title("Transaction Data Validation & Processing Platform")
st.caption("Validate international transaction datasets, generate clean output, "
           "and split intelligently — with deterministic rules at the core.")

uploaded = st.file_uploader("Upload a transactions CSV", type=["csv"])
if uploaded is not None and st.session_state.get("file_name") != uploaded.name:
    df = pd.read_csv(uploaded, dtype=str).fillna("")
    st.session_state.file_name = uploaded.name
    st.session_state.df = df
    st.session_state.profile = P.profile_dataframe(df)
    st.session_state.column_map = dict(st.session_state.profile["column_map"])
    for k in ("annotated", "summary", "insights", "recommendation", "config"):
        st.session_state.pop(k, None)

tab_prev, tab_val, tab_ins, tab_exp = st.tabs(
    ["1 · Preview & Columns", "2 · Validate", "3 · Insights", "4 · Export"]
)

# ----------------------------------------------------------------------
# TAB 1 — Preview & column mapping
# ----------------------------------------------------------------------
with tab_prev:
    if "df" not in st.session_state:
        st.info("⬆️ Upload a CSV file to begin.")
    else:
        df = st.session_state.df
        prof = st.session_state.profile
        c1, c2, c3 = st.columns(3)
        c1.metric("Rows", prof["n_rows"])
        c2.metric("Columns", prof["n_cols"])
        c3.metric("Countries detected", prof["distinct_countries"])

        st.subheader("Preview")
        st.dataframe(df.head(10))

        st.subheader("Column mapping")
        st.caption("Auto-detected from the headers. Correct any that are wrong.")
        options = ["(none)"] + list(df.columns)
        cols = st.columns(3)
        new_map = {}
        for i, role in enumerate(R.COLUMN_SYNONYMS.keys()):
            current = st.session_state.column_map.get(role) or "(none)"
            idx = options.index(current) if current in options else 0
            new_map[role] = cols[i % 3].selectbox(role, options, index=idx, key=f"map_{role}")
        st.session_state.column_map = new_map

# ----------------------------------------------------------------------
# TAB 2 — Validate
# ----------------------------------------------------------------------
with tab_val:
    if "df" not in st.session_state:
        st.info("⬆️ Upload a CSV first.")
    else:
        if st.button("▶ Run validation", type="primary"):
            cfg = build_config(st.session_state.column_map)
            annotated, summary = V.validate_dataframe(st.session_state.df, cfg)
            st.session_state.config = cfg
            st.session_state.annotated = annotated
            st.session_state.summary = summary
            st.session_state.insights = I.compute_insights(annotated, cfg)
            st.session_state.recommendation = Rec.recommend_chunking(
                st.session_state.profile, st.session_state.insights
            )

        if "summary" in st.session_state:
            s = st.session_state.summary
            c1, c2, c3 = st.columns(3)
            c1.metric("Total rows", s["total_rows"])
            c2.metric("Valid", s["valid_rows"])
            c3.metric("Invalid", s["invalid_rows"])

            if s["error_breakdown"]:
                st.subheader("Error breakdown")
                st.bar_chart(pd.Series(s["error_breakdown"], name="errors"))

            st.subheader("Invalid rows")
            ann = st.session_state.annotated
            inv = ann[ann["validation_status"] == "Invalid"]
            st.dataframe(inv.head(50))
        else:
            st.info("Click **Run validation** to check the dataset.")

# ----------------------------------------------------------------------
# TAB 3 — Insights
# ----------------------------------------------------------------------
with tab_ins:
    if "insights" not in st.session_state:
        st.info("Run validation first (tab 2).")
    else:
        ins = st.session_state.insights
        st.subheader("Validation summary")
        st.text(I.build_summary_text(ins))

        col1, col2 = st.columns(2)
        with col1:
            if ins["error_breakdown"]:
                st.caption("Failures by category")
                st.bar_chart(pd.Series(ins["error_breakdown"], name="count"))
        with col2:
            if ins["errors_by_country"]:
                st.caption("Invalid rows by country")
                st.bar_chart(pd.Series(ins["errors_by_country"], name="count"))

        if ins["recommended_actions"]:
            st.subheader("Recommended corrective actions")
            for i, action in enumerate(ins["recommended_actions"], 1):
                st.markdown(f"{i}. {action}")

# ----------------------------------------------------------------------
# TAB 4 — Export
# ----------------------------------------------------------------------
with tab_exp:
    if "annotated" not in st.session_state:
        st.info("Run validation first (tab 2).")
    else:
        ann = st.session_state.annotated
        cfg = st.session_state.config
        rec = st.session_state.recommendation

        st.subheader("Smart chunking recommendation")
        st.info(f"**Recommended:** {STRATEGY_LABELS[rec['strategy']]}\n\n{rec['reason']}")

        strategies = list(STRATEGY_LABELS.keys())
        chosen = st.selectbox(
            "Chunking strategy (override if you like)",
            strategies, index=strategies.index(rec["strategy"]),
            format_func=lambda s: STRATEGY_LABELS[s],
        )
        if chosen != rec["strategy"]:
            st.caption("↪ Overriding the recommended strategy.")

        chunk_size = st.session_state.get("chunk_size", 500)
        zip_bytes = Part.partition_and_zip(ann, chosen, chunk_size, cfg)
        import io, zipfile
        n_files = len(zipfile.ZipFile(io.BytesIO(zip_bytes)).namelist())
        st.caption(f"This strategy produces **{n_files}** output file(s) at {chunk_size} rows each.")

        st.divider()
        st.subheader("Downloads")
        cleaned = V.build_cleaned(ann, cfg)
        errors = ann[ann["validation_status"] == "Invalid"].drop(columns=["validation_status"])

        d1, d2, d3 = st.columns(3)
        d1.download_button("⬇ Cleaned valid rows (CSV)",
                           cleaned.to_csv(index=False).encode(),
                           "cleaned_valid.csv", "text/csv")
        d2.download_button("⬇ Error report (CSV)",
                           errors.to_csv(index=False).encode(),
                           "errors.csv", "text/csv")
        d3.download_button("⬇ Chunked output (ZIP)",
                           zip_bytes, "chunks.zip", "application/zip")

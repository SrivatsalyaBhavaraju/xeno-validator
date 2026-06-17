# Transaction Data Validation & Processing Platform

A web-based platform that validates international transaction datasets, generates
clean output and error reports, and intelligently splits large files for
downstream processing.

Built for the Xeno Implementation Internship assignment (Part 4 — AI Empowerment).

## Features

- **Comprehensive validation** — country-specific phone rules (config-driven, with a
  `phonenumbers` library fallback), strict date/time format checks, amount and
  payment-mode validation, required-field and duplicate detection.
- **Operational insights** — failure breakdown by category, error distribution by
  country, top failure cause, and recommended corrective actions.
- **Smart chunking recommendation** — a transparent rule engine that suggests the
  most meaningful way to split the output (by validation status, country, payment
  mode, or plain size) and lets the user override it.
- **Clean outputs** — downloadable cleaned CSV, error report, and a ZIP of
  size-capped chunks.
- **Auto column detection** — maps arbitrary CSV headers to the expected roles.

## Tech stack

Python · pandas · phonenumbers · Streamlit (deployed on Streamlit Community Cloud).

## Project structure

| File | Role |
|------|------|
| `app.py` | Streamlit UI (Upload → Validate → Insights → Export) |
| `rules.py` | All configuration (phone rules, date formats, synonyms) |
| `profiler.py` | Dataset profiling + column auto-detection |
| `validators.py` | Deterministic validation engine |
| `insights.py` | Operational statistics + summary text |
| `recommender.py` | Smart chunking decision engine |
| `partitioner.py` | Semantic split + size capping |
| `chunker.py` | Size-based chunking helper |
| `generate_sample_data.py` | Synthetic dataset generator (for testing at scale) |
| `sample_data/` | Sample transaction CSVs |

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Design philosophy

Validation and chunking decisions are **deterministic** — same input, same output —
because data-quality checks must be reliable and reproducible. The system feels
intelligent through real statistics and a transparent recommendation engine, not a
black box.

# Desk Copilot

An AI copilot for trading desks that explains **why a portfolio moved**, flags **risk-limit breaches**, and **cites its sources**, built on real NSE market data.

> **Disclaimer:** This is a decision-support and learning project. It is not investment advice and should not be used to trade real money without expert review.

## The problem

Every morning a portfolio manager asks: *"Why is the book down 1.8% today?"*
Answering that means combining P&L attribution, exposure limits, and news, usually by hand and under time pressure. Desk Copilot automates this workflow.

## Core design principle

**The LLM never calculates money.**
All numbers (P&L, exposure, VaR) come from deterministic Python code. The LLM only explains those numbers and retrieves context (news, filings), and every claim must link back to a source or a tool output. This prevents hallucinated financials and keeps an audit trail.

## Status

| Phase | Scope | Status |
|---|---|---|
| 1 | Bronze ingestion (NSE bhavcopy) and Silver cleaning and validation | Done |
| 2 | Corporate actions (splits, bonus, dividends) and Gold layer | Planned |
| 3-4 | P&L attribution, exposure limits, VaR | Planned |
| 5 | RAG over news and filings | Planned |
| 6 | Tool-calling agents with citations and guardrails | Planned |
| 7 | API (FastAPI) and dashboard (Streamlit) | Planned |
| 8 | Evaluation, replay and backtesting, Docker, CI | Planned |

## Architecture

The data pipeline follows the medallion pattern (Bronze, Silver, Gold):

```mermaid
flowchart LR
    A[NSE bhavcopy] --> B[Bronze: raw files + manifest]
    B --> C[Silver: normalized, validated Parquet]
    C --> D[Gold: P&L, exposure, VaR]
    C --> Q[Quarantine: rejected rows]
    D --> E[Agent with tools]
    F[News and filings RAG] --> E
    E --> G[Explanation with citations]
```

| Layer | Purpose |
|---|---|
| **Bronze** | Raw files exactly as downloaded, never edited. A manifest records date, status, row count and SHA-256 fingerprint per file. |
| **Silver** | Standardized column names and types, EQ series only, validated rows. Rebuilt deterministically from Bronze. |
| **Quarantine** | Rows that failed validation, saved with a `reject_reason` instead of being silently dropped. |
| **Gold** | Analytics-ready tables (coming in Phase 2 and later). |

### Validation rules (Silver)

- Required fields must not be null
- Prices must be positive
- `high >= low`, and `open` and `close` must lie within `[low, high]`
- Volume must not be negative
- No duplicate `(trade_date, symbol, series)` keys

## Tech stack

| Area | Tools |
|---|---|
| Language | Python 3.10+ |
| Ingestion | `nse` (unofficial NSE client) |
| Processing | pandas, pyarrow (Parquet) |
| Querying | DuckDB |
| Testing | pytest |
| Planned | FastAPI, Streamlit, vector store + BM25 retrieval, LLM tool-calling agents, Docker, GitHub Actions |

## Project structure

```text
desk-copilot/
├── src/desk_copilot/
│   ├── config.py                 # paths and settings
│   ├── ingest/nse_bronze.py      # Bronze ingestion (idempotent, with manifest)
│   └── transform/silver_equity.py# Normalize, validate, quarantine, write
├── tests/test_silver.py
├── scripts/peek.py               # quick DuckDB queries over Silver
├── requirements.txt
└── pyproject.toml
```

## Quickstart (Windows PowerShell)

```powershell
git clone https://github.com/<your-username>/desk-copilot.git
cd desk-copilot
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .

pytest -v
python -m desk_copilot.ingest.nse_bronze --start 2026-09-14 --end 2026-09-30
python -m desk_copilot.transform.silver_equity
python scripts\peek.py
```

On macOS or Linux, activate the environment with `source .venv/bin/activate`.

Re-running the ingestion is safe: already-downloaded dates are skipped (idempotent).

## Data notes

- Market data is fetched from NSE through an **unofficial** client library. It is rate-limited and NSE may change its file formats; the Silver step fails loudly on unknown formats instead of producing silently wrong data.
- Raw and processed data live in `data/`, which is git-ignored. Please review NSE's terms of use before redistributing any data.
- Known pitfalls this project is designed around: survivorship bias, corporate actions, adjusted vs raw prices, look-ahead bias, and market holidays.

## License

To be decided.
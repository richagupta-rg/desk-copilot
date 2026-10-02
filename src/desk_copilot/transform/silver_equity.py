"""
Silver layer: Bronze raw CSV -> clean, typed, validated Parquet.

NVQW:  Normalize -> Validate -> Quarantine -> Write
Bronze ko kabhi nahi chhuta. Silver hamesha Bronze se dobara ban sakta hai (deterministic rebuild).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from desk_copilot.config import (
    BRONZE_NSE_EQUITY_DIR,
    QUARANTINE_EQUITY_PATH,
    SILVER_EQUITY_PATH,
    ensure_dirs,
    get_logger,
)

log = get_logger("silver")

# Naya NSE format (UDiFF) ke column names -> hamare standard names
UDIFF_MAP = {
    "TradDt": "trade_date", "TckrSymb": "symbol", "SctySrs": "series", "ISIN": "isin",
    "OpnPric": "open", "HghPric": "high", "LwPric": "low", "ClsPric": "close",
    "LastPric": "last", "PrvsClsgPric": "prev_close",
    "TtlTradgVol": "volume", "TtlTrfVal": "turnover", "TtlNbOfTxsExctd": "trades",
}

# Purana format
LEGACY_MAP = {
    "TIMESTAMP": "trade_date", "SYMBOL": "symbol", "SERIES": "series", "ISIN": "isin",
    "OPEN": "open", "HIGH": "high", "LOW": "low", "CLOSE": "close",
    "LAST": "last", "PREVCLOSE": "prev_close",
    "TOTTRDQTY": "volume", "TOTTRDVAL": "turnover", "TOTALTRADES": "trades",
}

PRICE_COLS = ["open", "high", "low", "close", "prev_close"]
NUMERIC_COLS = PRICE_COLS + ["last", "volume", "turnover", "trades"]
REQUIRED_COLS = ["trade_date", "symbol", "series"] + PRICE_COLS + ["volume"]
KEY_COLS = ["trade_date", "symbol", "series"]


# ---------------------------------------------------------------- N: Normalize
def normalize(raw: pd.DataFrame, source_file: str = "") -> pd.DataFrame:
    """Raw (sab string) DataFrame -> standard column names, types, sirf EQ series."""
    raw = raw.copy()
    raw.columns = [str(c).strip() for c in raw.columns]

    if "TckrSymb" in raw.columns:
        col_map = UDIFF_MAP
    elif "SYMBOL" in raw.columns:
        col_map = LEGACY_MAP
    else:
        raise ValueError(
            f"Unknown bhavcopy format in {source_file}. Columns mile: {list(raw.columns)}"
        )

    df = raw[[c for c in col_map if c in raw.columns]].rename(columns=col_map)

    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"{source_file}: required columns gayab: {missing}")

    # Text columns: extra spaces hatao
    for c in ("symbol", "series", "isin"):
        if c in df.columns:
            df[c] = df[c].astype("string").str.strip()

    df = df[df["series"] == "EQ"].copy()  # abhi sirf normal equity

    # Types: galat value -> NaN (validation me pakdi jayegi, crash nahi)
    df["trade_date"] = pd.to_datetime(df["trade_date"], errors="coerce", format="mixed")
    for c in NUMERIC_COLS:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    df["source_file"] = source_file  # lineage
    return df.reset_index(drop=True)


# ----------------------------------------------------------------- V: Validate
def validate(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(good, bad) return karta hai. bad me 'reject_reason' column hota hai."""
    oc_max = df[["open", "close"]].max(axis=1)
    oc_min = df[["open", "close"]].min(axis=1)

    rules = {
        "null_required": df[REQUIRED_COLS].isna().any(axis=1),
        "non_positive_price": (df[PRICE_COLS] <= 0).any(axis=1),
        "high_lt_low": df["high"] < df["low"],
        "ohlc_out_of_range": (df["high"] < oc_max) | (df["low"] > oc_min),
        "negative_volume": df["volume"] < 0,
        "duplicate_key": df.duplicated(subset=KEY_COLS, keep="first"),
    }

    reasons = pd.Series("", index=df.index)
    for name, mask in rules.items():
        reasons = reasons.where(~mask, reasons + name + ";")

    bad_mask = reasons != ""
    good = df[~bad_mask].copy()
    bad = df[bad_mask].copy()
    bad["reject_reason"] = reasons[bad_mask]
    return good, bad


# ------------------------------------------------------ Q + W: Quarantine, Write
def build_silver() -> None:
    ensure_dirs()
    files = sorted(Path(BRONZE_NSE_EQUITY_DIR).glob("*.csv"))
    if not files:
        log.warning("Bronze me koi CSV nahi mili. Pehle nse_bronze chalao.")
        return

    frames = []
    for f in files:
        raw = pd.read_csv(f, dtype=str, skipinitialspace=True)  # sab string, types hum decide karenge
        frames.append(normalize(raw, source_file=f.name))

    df = pd.concat(frames, ignore_index=True)
    df = df.sort_values(["symbol", "trade_date"]).reset_index(drop=True)

    good, bad = validate(df)

    good.to_parquet(SILVER_EQUITY_PATH, index=False)  # overwrite = deterministic rebuild
    if len(bad):
        bad.to_parquet(QUARANTINE_EQUITY_PATH, index=False)
    elif QUARANTINE_EQUITY_PATH.exists():
        QUARANTINE_EQUITY_PATH.unlink()  # purani rejected file hata do

    log.info("Files read: %d | rows in: %d | silver: %d | quarantined: %d",
             len(files), len(df), len(good), len(bad))
    if len(bad):
        # Har rule se kitni rows gayi (ek row ke multiple reasons ho sakte hain)
        counts = bad["reject_reason"].str.rstrip(";").str.split(";").explode().value_counts()
        for reason, n in counts.items():
            log.info("  rejected [%s]: %d", reason, n)


if __name__ == "__main__":
    build_silver()
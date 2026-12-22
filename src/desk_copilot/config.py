"""Central Config: All paths and settings are here. Other files will import from this location."""

import logging
from pathlib import Path

# config.py ka path: <root>/src/desk_copilot/config.py  ->  parents[2] = <root>
PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
BRONZE_NSE_EQUITY_DIR = DATA_DIR / "bronze" / "nse" / "equity"
SILVER_DIR = DATA_DIR / "silver"
QUARANTINE_DIR = DATA_DIR / "quarantine"
TMP_NSE_DIR = DATA_DIR / "_tmp_nse"

MANIFEST_PATH = BRONZE_NSE_EQUITY_DIR / "_manifest.jsonl"
SILVER_EQUITY_PATH = SILVER_DIR / "equity_daily.parquet"
QUARANTINE_EQUITY_PATH = QUARANTINE_DIR / "equity_daily_rejected.parquet"

# NSE server pe pressure kam rakhne ke liye har asli request ke baad wait
SLEEP_SECONDS = 1.0


def ensure_dirs() -> None:
    """Ensure that all required directories exist."""
    for d in (BRONZE_NSE_EQUITY_DIR, SILVER_DIR, QUARANTINE_DIR, TMP_NSE_DIR):
        d.mkdir(parents=True, exist_ok=True)


def get_logger(name: str) -> logging.Logger:
    """Logs with timestamps. Better than print(): includes level, time, and source name."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )
    return logging.getLogger(name)
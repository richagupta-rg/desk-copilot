"""
Bronze layer: NSE equity bhavcopy ko raw haalat me store karta hai.

Rules:
  1. Raw data me koi cleaning nahi.
  2. Idempotent: dobara chalane par duplicate nahi.
  3. Har attempt manifest me likho.
"""

import argparse
import hashlib
import json
import shutil
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from nse import NSE  # unofficial NSE client

from desk_copilot.config import (
    BRONZE_NSE_EQUITY_DIR,
    MANIFEST_PATH,
    SLEEP_SECONDS,
    TMP_NSE_DIR,
    ensure_dirs,
    get_logger,
)

log = get_logger("bronze")


def sha256_of(path: Path) -> str:
    """File ka fingerprint (chunks me padhta hai, badi file par bhi memory safe)."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def count_rows(path: Path) -> int | None:
    """CSV ki rows (header chhod ke). CSV nahi hai toh None."""
    if path.suffix.lower() != ".csv":
        return None
    with open(path, "rb") as f:
        return max(sum(1 for _ in f) - 1, 0)


def already_downloaded(d: date) -> bool:
    return any(BRONZE_NSE_EQUITY_DIR.glob(f"{d.isoformat()}.*"))


def log_manifest(record: dict) -> None:
    with open(MANIFEST_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def ingest_one_day(nse: NSE, d: date) -> str:
    base = {"date": d.isoformat(), "fetched_at": datetime.now().isoformat(timespec="seconds")}

    if d.weekday() >= 5:  # 5 = Saturday, 6 = Sunday
        log_manifest({**base, "status": "skipped_weekend"})
        return "skipped_weekend"

    if already_downloaded(d):
        log_manifest({**base, "status": "exists"})
        return "exists"

    try:
        result = nse.equityBhavcopy(date=datetime.combine(d, datetime.min.time()))
        src = Path(result)
        if not src.exists():
            raise FileNotFoundError(f"Library ne path diya par file nahi mili: {src}")
    except Exception as e:
        # Holiday ya NSE ne abhi publish nahi kiya: normal case, crash nahi
        log_manifest({**base, "status": "no_data", "error": str(e)[:200]})
        return "no_data"

    dest = BRONZE_NSE_EQUITY_DIR / f"{d.isoformat()}{src.suffix}"
    shutil.copy2(src, dest)  # content untouched

    log_manifest({
        **base,
        "status": "ok",
        "file": dest.name,
        "bytes": dest.stat().st_size,
        "rows": count_rows(dest),
        "sha256": sha256_of(dest),
    })
    return "ok"


def daterange(start: date, end: date):
    for i in range((end - start).days + 1):
        yield start + timedelta(days=i)


def run(start: date, end: date) -> None:
    ensure_dirs()
    counts: dict[str, int] = {}
    with NSE(download_folder=str(TMP_NSE_DIR)) as nse:
        for d in daterange(start, end):
            status = ingest_one_day(nse, d)
            counts[status] = counts.get(status, 0) + 1
            log.info("%s  %s", d, status)
            if status in ("ok", "no_data"):  # sirf asli request ke baad sleep
                time.sleep(SLEEP_SECONDS)
    log.info("Summary: %s", counts)


def main() -> None:
    parser = argparse.ArgumentParser(description="NSE equity bhavcopy -> Bronze")
    parser.add_argument("--start", type=date.fromisoformat, help="YYYY-MM-DD")
    parser.add_argument("--end", type=date.fromisoformat, help="YYYY-MM-DD")
    args = parser.parse_args()

    end = args.end or date.today()
    start = args.start or (end - timedelta(days=10))
    run(start, end)


if __name__ == "__main__":
    main()
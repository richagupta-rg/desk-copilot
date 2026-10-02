import pandas as pd

from desk_copilot.transform.silver_equity import normalize, validate

UDIFF_COLS = [
    "TradDt", "TckrSymb", "SctySrs", "ISIN", "OpnPric", "HghPric", "LwPric",
    "ClsPric", "LastPric", "PrvsClsgPric", "TtlTradgVol", "TtlTrfVal", "TtlNbOfTxsExctd",
]


def _udiff(rows):
    return pd.DataFrame(rows, columns=UDIFF_COLS)


def _row(symbol, o="100", h="110", l="95", c="105", series="EQ"):
    return ["2026-09-29", symbol, series, "INE000A01010", o, h, l, c, c, "99", "1000", "105000", "50"]


def test_validate_splits_good_and_bad():
    raw = _udiff([
        _row("TCS"),
        _row("INFY"),
        _row("BAD", h="90"),   # high < low
        _row("NEG", o="-1"),   # negative price
        _row("TCS"),           # duplicate key
    ])
    good, bad = validate(normalize(raw, "t.csv"))
    assert set(good["symbol"]) == {"TCS", "INFY"}
    assert len(bad) == 3
    assert "high_lt_low" in bad.loc[bad["symbol"] == "BAD", "reject_reason"].iloc[0]
    assert "non_positive_price" in bad.loc[bad["symbol"] == "NEG", "reject_reason"].iloc[0]
    assert "duplicate_key" in bad.loc[bad["symbol"] == "TCS", "reject_reason"].iloc[0]


def test_non_eq_series_filtered_out():
    raw = _udiff([_row("TCS"), _row("XYZ", series="BE")])
    df = normalize(raw, "t.csv")
    assert list(df["symbol"]) == ["TCS"]


def test_legacy_format_supported():
    raw = pd.DataFrame([{
        "SYMBOL": "TCS", "SERIES": "EQ", "OPEN": "100", "HIGH": "110", "LOW": "95",
        "CLOSE": "105", "LAST": "105", "PREVCLOSE": "99", "TOTTRDQTY": "1000",
        "TOTTRDVAL": "105000", "TIMESTAMP": "29-SEP-2025", "TOTALTRADES": "50",
        "ISIN": "INE467B01029",
    }])
    df = normalize(raw, "old.csv")
    assert df.loc[0, "symbol"] == "TCS"
    assert df.loc[0, "trade_date"] == pd.Timestamp("2025-09-29")
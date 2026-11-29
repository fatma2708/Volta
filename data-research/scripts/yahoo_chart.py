"""Convertit le JSON de l'API chart (v8) de Yahoo Finance en DataFrame propre, sans modifier les valeurs.

Ce que renvoie Yahoo (vérifié lors de la récupération du 27/11/2026, voir research/data_quality_audit.md) :
- `timestamp` : secondes Unix du *début* de séance (9 h, heure de Berlin, pour Xetra).
- `indicators.quote[0]` : open, high, low, close, volume. `close` est ajusté des divisions d'actions
  mais PAS des dividendes (aide Yahoo : SLN28256).
- `indicators.adjclose[0].adjclose` : clôture ajustée des divisions et des dividendes (méthode CRSP).
- `events.dividends` / `events.splits` : opérations sur titres, indexées par date de détachement.
- Les prix sont livrés en float32 élargis en float64 (par ex. 18.96500015258789 pour 18,965).
  Le parsing brut les conserve tels quels ; `normalize_float32` retrouve le décimal le plus court
  et n'est appliqué que dans le jeu validé (avec journalisation).
"""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd

EXCHANGE_TZ = "Europe/Berlin"
PRICE_COLS = ["open", "high", "low", "close", "adj_close"]


def parse_chart_json(text: str) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Renvoie (prices, events, meta). Valeurs copiées telles que livrées ; les valeurs nulles restent NaN."""
    payload = json.loads(text)
    chart = payload.get("chart", {})
    if chart.get("error"):
        raise ValueError(f"Erreur de l'API chart Yahoo : {chart['error']}")
    results = chart.get("result") or []
    if len(results) != 1:
        raise ValueError(f"Un seul résultat attendu, {len(results)} reçus")
    res = results[0]
    ts = res.get("timestamp") or []
    quote = res["indicators"]["quote"][0]
    adj = (res["indicators"].get("adjclose") or [{}])[0].get("adjclose")
    n = len(ts)
    for key in ("open", "high", "low", "close", "volume"):
        if len(quote.get(key, [])) != n:
            raise ValueError(f"La colonne {key} a {len(quote.get(key, []))} valeurs pour {n} horodatages")
    if adj is not None and len(adj) != n:
        raise ValueError("longueur de adjclose incohérente")

    stamp = pd.to_datetime(pd.Series(ts, dtype="int64"), unit="s", utc=True)
    local = stamp.dt.tz_convert(EXCHANGE_TZ)
    df = pd.DataFrame({
        "date": local.dt.tz_localize(None).dt.normalize(),
        "timestamp_utc": pd.Series(ts, dtype="int64"),
        "session_start_local": local.dt.strftime("%Y-%m-%d %H:%M"),
        "open": pd.array(quote["open"], dtype="Float64").astype("float64"),
        "high": pd.array(quote["high"], dtype="Float64").astype("float64"),
        "low": pd.array(quote["low"], dtype="Float64").astype("float64"),
        "close": pd.array(quote["close"], dtype="Float64").astype("float64"),
        "adj_close": pd.array(adj if adj is not None else [None] * n, dtype="Float64").astype("float64"),
        "volume": pd.array(quote["volume"], dtype="Int64"),
    })
    meta = dict(res.get("meta", {}))
    df.insert(0, "symbol", meta.get("symbol"))
    df["currency"] = meta.get("currency")

    rows = []
    for kind, items in (res.get("events") or {}).items():
        for item in items.values():
            d = pd.Timestamp(item["date"], unit="s", tz="UTC").tz_convert(EXCHANGE_TZ)
            rows.append({
                "symbol": meta.get("symbol"), "event": kind, "ex_date": d.tz_localize(None).normalize(),
                "amount": item.get("amount"), "numerator": item.get("numerator"),
                "denominator": item.get("denominator"), "split_ratio": item.get("splitRatio"),
            })
    events = pd.DataFrame(rows, columns=["symbol", "event", "ex_date", "amount", "numerator", "denominator", "split_ratio"])
    return df, events.sort_values("ex_date").reset_index(drop=True), meta


def normalize_float32(x: float) -> float:
    """Décimal le plus court correspondant à la même valeur float32 (18.96500015258789 -> 18.965).

    Même algorithme que scripts/browser_audit.js, pour que les deux implémentations concordent bit à bit.
    """
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return float("nan")
    target = np.float32(x)
    for p in range(1, 10):
        cand = float(f"{float(x):.{p}g}")
        if np.float32(cand) == target:
            return cand
    return float(x)


def normalize_prices(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for c in PRICE_COLS:
        out[c] = out[c].map(normalize_float32)
    return out

"""Audit de qualité des données de VOLTA (phase 1).

Lit les réponses brutes de l'API chart de Yahoo, sans jamais les modifier, et écrit :
    inspected/data_quality_report.json   une section par instrument + alignement avec le benchmark
    inspected/anomaly_report.csv         chaque observation signalée, avec preuves et étiquette suggérée
    validated/<slug>_validated.csv/.parquet  lignes exploitables uniquement, avec colonnes de signalement
                                             (aucun remplissage, aucune suppression de valeurs extrêmes)
    validated/transformation_log.json    chaque modification entre brut et validé

Usage :
    python scripts/data_audit.py raw/yahoo/<run_id>

Les mêmes règles sont implémentées dans scripts/browser_audit.js ; tests/test_pipeline.py vérifie
que les deux implémentations donnent le même résultat sur les données réelles.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from xetra_calendar import expected_sessions, holiday_name  # noqa: E402
from yahoo_chart import PRICE_COLS, normalize_prices, parse_chart_json  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

# Seuils (transparents, documentés dans research/data_methodology.md)
EWMA_LAMBDA = 0.94
ROBUST_Z_RETURN = 5.0      # |r - médiane| / (1,4826 * MAD) sur tout l'échantillon
COND_Z_RETURN = 4.0        # |r_t| / sigma_EWMA(t-1)
ROBUST_Z_VOLUME = 5.0      # log-volume face à la médiane / MAD des 60 séances précédentes
ROBUST_Z_GAP = 6.0         # écart d'ouverture log(open_t / close_t-1), tout l'échantillon
BENCH_CONFIRM_Z = 3.0
VOLUME_CONFIRM_Z = 3.0
REVERSAL_SHARE = 0.8
XETRA_CLOSE_LOCAL = "17:40"  # le fixing de clôture se termine vers 17 h 35 (heure de Paris)


def robust_z(x: pd.Series) -> pd.Series:
    med = x.median()
    mad = (x - med).abs().median()
    return (x - med) / (1.4826 * mad) if mad > 0 else x * np.nan


def ewma_sigma(r: pd.Series, lam: float = EWMA_LAMBDA, init: int = 20) -> pd.Series:
    """sigma_t n'utilise que les rendements jusqu'à t-1 (aucun regard vers le futur)."""
    vals = r.to_numpy(dtype=float)
    out = np.full(len(vals), np.nan)
    if len(vals) <= init:
        return pd.Series(out, index=r.index)
    var = float(np.var(vals[:init], ddof=1))
    for t in range(init, len(vals)):
        out[t] = np.sqrt(var)
        var = lam * var + (1 - lam) * vals[t] ** 2
    return pd.Series(out, index=r.index)


def trailing_volume_z(vol: pd.Series, window: int = 60, min_periods: int = 20) -> pd.Series:
    lv = np.log(vol.where(vol > 0).astype(float))
    prev = lv.shift(1)
    med = prev.rolling(window, min_periods=min_periods).median()
    # MAD de la fenêtre glissante autour de sa propre médiane, passé uniquement
    mad = prev.rolling(window, min_periods=min_periods).apply(lambda w: np.nanmedian(np.abs(w - np.nanmedian(w))), raw=True)
    return (lv - med) / (1.4826 * mad)


def audit_instrument(slug: str, text: str, retrieved_at_utc: str | None = None) -> dict:
    raw, events, meta = parse_chart_json(text)
    is_index = meta.get("instrumentType") == "INDEX"
    rep: dict = {"slug": slug, "symbol": meta.get("symbol"), "name": meta.get("longName"),
                 "exchange": meta.get("fullExchangeName"), "currency": meta.get("currency"),
                 "instrument_type": meta.get("instrumentType"), "timezone": meta.get("exchangeTimezoneName")}
    log: list[dict] = []
    flags: list[dict] = []

    # Schéma
    rep["schema"] = {
        "rows": int(len(raw)), "columns": {c: str(t) for c, t in raw.dtypes.items()},
        "missing_per_column": {c: int(raw[c].isna().sum()) for c in raw.columns},
        "first_date": str(raw["date"].min().date()), "last_date": str(raw["date"].max().date()),
        "units": {"prices": f"{meta.get('currency')} per share" if not is_index else "index points",
                  "volume": "shares (Xetra)" if not is_index else "not meaningful for an index"},
    }

    # Intégrité structurelle
    value_cols = ["open", "high", "low", "close", "volume"]
    phantom = raw[raw[value_cols].isna().all(axis=1)]
    partial = raw[raw["close"].isna() & ~raw.index.isin(phantom.index)]
    rep["integrity"] = {
        "duplicate_dates": int(raw["date"].duplicated().sum()),
        "timestamps_strictly_increasing": bool(raw["timestamp_utc"].is_monotonic_increasing and raw["timestamp_utc"].is_unique),
        "weekend_rows": int((raw["date"].dt.dayofweek >= 5).sum()),
        "session_start_local_times": raw["session_start_local"].str[11:].value_counts().to_dict(),
        "phantom_rows_all_null": [{"date": str(d.date()), "xetra_holiday": holiday_name(d.date())} for d in phantom["date"]],
        "partial_rows_close_null": [{"date": str(r.date.date()), "open": r.open, "high": r.high, "low": r.low,
                                     "volume": None if pd.isna(r.volume) else int(r.volume)} for r in partial.itertuples()],
    }
    for d in phantom["date"]:
        log.append({"slug": slug, "date": str(d.date()), "action": "dropped_row", "reason": "all OHLCV values null (phantom row)"})
    for d in partial["date"]:
        log.append({"slug": slug, "date": str(d.date()), "action": "dropped_row",
                    "reason": "close and adj_close null while open/high/low present: incomplete session"})

    v = raw.drop(index=phantom.index.union(partial.index)).sort_values("date").reset_index(drop=True)
    v = normalize_prices(v)
    log.append({"slug": slug, "date": None, "action": "normalized_prices",
                "reason": "float32 artefacts converted to shortest decimal (e.g. 18.96500015258789 -> 18.965)"})

    # Calendrier
    exp = expected_sessions(v["date"].min().date(), v["date"].max().date())
    have = pd.DatetimeIndex(v["date"])
    missing = exp.difference(have)
    extra = have.difference(exp)
    rep["calendar"] = {
        "valid_sessions": int(len(v)), "expected_xetra_sessions": int(len(exp)),
        "missing_sessions": [str(d.date()) for d in missing],
        "sessions_on_rule_holidays_or_weekends": [{"date": str(d.date()), "holiday": holiday_name(d.date())} for d in extra],
    }

    # Validité numérique
    prices = v[PRICE_COLS]
    rep["numeric"] = {
        "non_finite_prices": int((~np.isfinite(prices.to_numpy(dtype=float))).sum()),
        "non_positive_prices": int((prices <= 0).sum().sum()),
        "negative_volume": int((v["volume"] < 0).sum()),
        "zero_volume_rows": int((v["volume"] == 0).sum()),
        "first_nonzero_volume_date": (str(v.loc[v["volume"] > 0, "date"].min().date()) if (v["volume"] > 0).any() else None),
    }

    # Relations OHLC (sur prix normalisés, comparaison exacte)
    rules = {
        "high_ge_open": v["high"] >= v["open"], "high_ge_close": v["high"] >= v["close"],
        "high_ge_low": v["high"] >= v["low"], "low_le_open": v["low"] <= v["open"],
        "low_le_close": v["low"] <= v["close"], "prices_positive": (v[["open", "high", "low", "close"]] > 0).all(axis=1),
    }
    bad = ~pd.concat(rules, axis=1)
    v["ohlc_violation"] = bad.any(axis=1)
    v["flat_bar"] = (v["open"] == v["high"]) & (v["high"] == v["low"]) & (v["low"] == v["close"])
    rep["ohlc"] = {"violations_per_rule": {k: int(b.sum()) for k, b in bad.items()},
                   "rows_with_violation": [{"date": str(r.date.date()), "open": r.open, "high": r.high, "low": r.low,
                                            "close": r.close, "rules": [k for k in rules if bad.loc[i, k]]}
                                           for i, r in v[v["ohlc_violation"]].iterrows()],
                   "flat_bars": [str(d.date()) for d in v.loc[v["flat_bar"], "date"]]}
    for i, r in v[v["ohlc_violation"]].iterrows():
        flags.append({"slug": slug, "date": r["date"], "check": "ohlc_violation", "value": None,
                      "detail": ", ".join(k for k in rules if bad.loc[i, k])})

    # Rendements
    pos = pd.Series(np.searchsorted(exp, have), index=v.index)
    v["sessions_spanned"] = pos.diff()
    v["ret_simple_close"] = v["close"].pct_change()
    v["ret_log_close"] = np.log(v["close"]).diff()
    v["ret_simple_adj"] = v["adj_close"].pct_change()
    v["ret_log_adj"] = np.log(v["adj_close"]).diff()
    r = v["ret_log_adj"]
    v["z_robust"] = robust_z(r)
    v["sigma_ewma_prev"] = ewma_sigma(r.dropna()).reindex(v.index)
    v["z_conditional"] = r / v["sigma_ewma_prev"]
    v["gap_log"] = np.log(v["open"] / v["close"].shift(1))
    v["z_gap"] = robust_z(v["gap_log"])
    v["volume_z"] = trailing_volume_z(v["volume"]) if not is_index else np.nan
    v["ret_flag"] = (v["z_robust"].abs() >= ROBUST_Z_RETURN) | (v["z_conditional"].abs() >= COND_Z_RETURN)
    v["gap_flag"] = v["z_gap"].abs() >= ROBUST_Z_GAP
    v["volume_spike"] = v["volume_z"] >= ROBUST_Z_VOLUME
    v["zero_volume"] = v["volume"] == 0
    v["multi_session_return"] = v["sessions_spanned"] > 1
    ex_dates = set(events.loc[events["event"] == "dividends", "ex_date"]) | set(events.loc[events["event"] == "splits", "ex_date"])
    v["corporate_action_exdate"] = v["date"].isin(ex_dates)

    lr = v["ret_log_adj"].dropna()
    rep["returns"] = {
        "basis": "log returns on adj_close between consecutive valid sessions",
        "n": int(len(lr)), "mean_daily": float(lr.mean()), "std_daily": float(lr.std()),
        "annualized_vol_full_sample": float(lr.std() * np.sqrt(252)),
        "skew": float(lr.skew()), "excess_kurtosis": float(lr.kurt()),
        "min": {"date": str(v.loc[lr.idxmin(), "date"].date()), "log": float(lr.min()), "simple": float(v.loc[lr.idxmin(), "ret_simple_adj"])},
        "max": {"date": str(v.loc[lr.idxmax(), "date"].date()), "log": float(lr.max()), "simple": float(v.loc[lr.idxmax(), "ret_simple_adj"])},
        "flagged_returns": int(v["ret_flag"].sum()), "flagged_gaps": int(v["gap_flag"].sum()),
        "volume_spikes": int(v["volume_spike"].sum()), "multi_session_returns": int(v["multi_session_return"].sum()),
        "thresholds": {"robust_z": ROBUST_Z_RETURN, "conditional_z": COND_Z_RETURN, "ewma_lambda": EWMA_LAMBDA,
                       "gap_robust_z": ROBUST_Z_GAP, "volume_robust_z": ROBUST_Z_VOLUME},
    }
    for _, x in v[v["ret_flag"]].iterrows():
        flags.append({"slug": slug, "date": x["date"], "check": "extreme_return", "value": x["ret_simple_adj"],
                      "detail": f"log={x['ret_log_adj']:.4f} z_robust={x['z_robust']:.1f} z_cond={x['z_conditional']:.1f}"})
    for _, x in v[v["gap_flag"]].iterrows():
        flags.append({"slug": slug, "date": x["date"], "check": "overnight_gap", "value": float(np.expm1(x["gap_log"])),
                      "detail": f"open={x['open']} prev_close={v['close'].shift(1)[_]} z_gap={x['z_gap']:.1f}"})
    for _, x in v[v["volume_spike"]].iterrows():
        flags.append({"slug": slug, "date": x["date"], "check": "volume_spike", "value": float(x["volume"]),
                      "detail": f"volume_z={x['volume_z']:.1f} vs trailing 60 sessions"})

    # Facteur d'ajustement (adj_close / close)
    fct = v["adj_close"] / v["close"]
    step = fct.shift(1) / fct
    is_step = (step - 1).abs() > 1e-5
    steps = v.loc[is_step, ["date"]].copy()
    steps["ratio"] = step[is_step]
    checks = []
    for i, srow in steps.iterrows():
        prev_close = v.loc[i - 1, "close"]
        ev = events[events["ex_date"] == srow["date"]]
        expected = None
        if len(ev) and ev.iloc[0]["event"] == "dividends":
            expected = 1 - ev.iloc[0]["amount"] / prev_close
        checks.append({"date": str(srow["date"].date()), "implied_ratio": float(srow["ratio"]),
                       "event": None if ev.empty else ev.iloc[0]["event"],
                       "amount": None if ev.empty else ev.iloc[0]["amount"],
                       "prev_close": float(prev_close), "expected_ratio_crsp": expected,
                       "abs_diff": None if expected is None else abs(float(srow["ratio"]) - expected)})
    rep["adjustment"] = {
        "events": [{"event": e.event, "ex_date": str(e.ex_date.date()), "amount": e.amount} for e in events.itertuples()],
        "factor_steps": checks,
        "events_without_factor_step": [str(d.date()) for d in ex_dates if d not in set(steps["date"])],
        "adj_equals_close_after_last_event": bool((fct[v["date"] >= max(ex_dates)] - 1).abs().max() < 1e-6) if ex_dates else None,
        "close_is": "split-adjusted, not dividend-adjusted (Yahoo definition)",
    }

    # Dernière barre
    if retrieved_at_utc:
        ra = pd.Timestamp(retrieved_at_utc).tz_convert("Europe/Berlin")
        last = v["date"].max()
        rep["last_bar"] = {"retrieved_at_local": str(ra), "last_valid_session": str(last.date()),
                           "last_valid_session_may_be_partial": bool(last.date() == ra.date() and ra.strftime("%H:%M") < XETRA_CLOSE_LOCAL)}

    v.attrs["slug"] = slug
    return {"report": rep, "validated": v, "flags": flags, "log": log, "events": events, "raw": raw}


def align_with_benchmark(asset: pd.DataFrame, bench: pd.DataFrame, asset_col: str, bench_col: str) -> dict:
    """Aligner D'ABORD sur les séances valides communes, puis calculer les rendements : les deux jambes couvrent le même intervalle."""
    a = asset.set_index("date")[asset_col]
    b = bench.set_index("date")[bench_col]
    lo, hi = max(a.index.min(), b.index.min()), min(a.index.max(), b.index.max())
    a_in, b_in = a.loc[lo:hi], b.loc[lo:hi]
    common = a_in.index.intersection(b_in.index)
    px = pd.concat({"asset": a_in.loc[common], "bench": b_in.loc[common]}, axis=1)
    rets = np.log(px).diff().dropna()
    return {
        "asset_col": asset_col, "bench_col": bench_col, "overlap": [str(lo.date()), str(hi.date())],
        "asset_only_dates": [str(d.date()) for d in a_in.index.difference(b_in.index)],
        "bench_only_dates": [str(d.date()) for d in b_in.index.difference(a_in.index)],
        "aligned_sessions": int(len(px)), "aligned_returns": int(len(rets)),
        "corr_daily_log_returns": float(rets["asset"].corr(rets["bench"])),
        "beta_full_sample_ols": float(rets.cov().loc["asset", "bench"] / rets["bench"].var()),
        "ann_vol_asset": float(rets["asset"].std() * np.sqrt(252)), "ann_vol_bench": float(rets["bench"].std() * np.sqrt(252)),
    }, rets


def classify(flags: pd.DataFrame, asset: pd.DataFrame, bench: pd.DataFrame) -> pd.DataFrame:
    """Étiquette *suggérée* par règles pour les rendements signalés ; le verdict final est rédigé par un humain."""
    bz = bench.set_index("date")["z_robust"]
    br = bench.set_index("date")["ret_simple_adj"]
    av = asset.set_index("date")
    labels, evidence = [], []
    for _, f in flags.iterrows():
        if f["check"] != "extreme_return":
            labels.append({"ohlc_violation": "potential_data_error", "volume_spike": "unknown_anomaly",
                           "overnight_gap": "unknown_anomaly"}.get(f["check"], "unknown_anomaly"))
            evidence.append("")
            continue
        d = f["date"]
        r = av.loc[d, "ret_log_adj"]
        nxt = av["ret_log_adj"].shift(-1).get(d)
        vz = av.loc[d, "volume_z"] if "volume_z" in av else np.nan
        b = bz.get(d, np.nan)
        ev = [f"bench_z={b:.1f} bench_ret={br.get(d, np.nan):.2%}", f"volume_z={vz:.1f}", f"next_log={nxt:.4f}"]
        if av.loc[d, "corporate_action_exdate"]:
            lab = "corporate_action"
        elif pd.notna(b) and abs(b) >= BENCH_CONFIRM_Z and np.sign(b) == np.sign(r):
            lab = "genuine_market_movement (market-wide)"
        elif pd.notna(vz) and vz >= VOLUME_CONFIRM_Z:
            lab = "genuine_market_movement (idiosyncratic, volume-confirmed)"
        elif pd.notna(nxt) and np.sign(nxt) == -np.sign(r) and abs(nxt) >= REVERSAL_SHARE * abs(r):
            lab = "potential_data_error (full reversal, no volume)"
        else:
            lab = "unknown_anomaly"
        labels.append(lab)
        evidence.append("; ".join(ev))
    out = flags.copy()
    out["suggested_label"] = labels
    out["evidence"] = evidence
    return out


def run(raw_dir: Path, out_root: Path = ROOT) -> dict:
    files = {p.name.replace("_raw.json", ""): p for p in sorted(raw_dir.glob("*_raw.json"))}
    if not files:
        raise SystemExit(f"Aucun fichier *_raw.json dans {raw_dir}")
    results = {}
    for slug, path in files.items():
        meta_path = path.with_name(f"{slug}_raw.meta.json")
        meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
        results[slug] = audit_instrument(slug, path.read_text(encoding="utf-8"), meta.get("retrieved_at_utc"))
        results[slug]["report"]["source_file"] = {"path": str(path.relative_to(out_root)) if path.is_relative_to(out_root) else str(path),
                                                  **{k: meta.get(k) for k in ("sha256", "retrieved_at_utc", "url", "params")}}

    report = {"generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "instruments": {s: r["report"] for s, r in results.items()}, "alignment": {}}
    flags = pd.DataFrame([f for r in results.values() for f in r["flags"]])
    if {"siemens_energy", "dax_price"} <= results.keys():
        asset, bench = results["siemens_energy"]["validated"], results["dax_price"]["validated"]
        report["alignment"]["price_vs_dax_price_index"], _ = align_with_benchmark(asset, bench, "close", "close")
        if "dax" in results:
            report["alignment"]["total_return_vs_dax_tr"], _ = align_with_benchmark(asset, results["dax"]["validated"], "adj_close", "close")
            tr, pr = results["dax"]["validated"].set_index("date")["close"], bench.set_index("date")["close"]
            both = pd.concat({"tr": np.log(tr).diff(), "pr": np.log(pr).diff()}, axis=1).dropna()
            yearly = (both["tr"] - both["pr"]).groupby(both.index.year).sum()
            report["alignment"]["dax_tr_minus_price_log_return_by_year"] = {int(k): float(x) for k, x in yearly.items()}
        if not flags.empty:
            is_asset = flags["slug"] == "siemens_energy"
            flags.loc[is_asset, ["suggested_label", "evidence"]] = classify(flags[is_asset], asset, bench)[["suggested_label", "evidence"]].values

    (out_root / "inspected").mkdir(parents=True, exist_ok=True)
    (out_root / "validated").mkdir(parents=True, exist_ok=True)
    (out_root / "inspected" / "data_quality_report.json").write_text(json.dumps(report, indent=2, default=str))
    if not flags.empty:
        flags.sort_values(["slug", "date"]).to_csv(out_root / "inspected" / "anomaly_report.csv", index=False, date_format="%Y-%m-%d")
    logs = []
    for slug, r in results.items():
        keep = ["symbol", "date", "open", "high", "low", "close", "adj_close", "volume", "currency", "sessions_spanned",
                "ret_simple_adj", "ret_log_adj", "ret_simple_close", "ret_log_close", "ohlc_violation", "flat_bar",
                "zero_volume", "ret_flag", "gap_flag", "volume_spike", "multi_session_return", "corporate_action_exdate"]
        val = r["validated"][keep]
        val.to_csv(out_root / "validated" / f"{slug}_validated.csv", index=False, date_format="%Y-%m-%d")
        try:
            val.to_parquet(out_root / "validated" / f"{slug}_validated.parquet", index=False)
        except ImportError:
            pass
        logs += r["log"]
    (out_root / "validated" / "transformation_log.json").write_text(json.dumps(logs, indent=2))
    return {"report": report, "flags": flags, "results": results}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("raw_dir", type=Path)
    args = ap.parse_args()
    out = run(args.raw_dir)
    print(json.dumps({s: {"rows": r["schema"]["rows"], "missing_sessions": len(r["calendar"]["missing_sessions"]),
                          "flags": r["returns"]["flagged_returns"]} for s, r in out["report"]["instruments"].items()}, indent=2))

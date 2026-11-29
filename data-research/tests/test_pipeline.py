"""Tests du pipeline de données de VOLTA (phase 1).

Les fixtures sont de vrais extraits de réponses Yahoo (42 séances d'ENR.DE et de ^GDAXIP récupérées
le 27/11/2026, couvrant les deux dividendes, le krach de juin 2023 et la dernière séance incomplète).
"""
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import data_audit as A  # noqa: E402
from xetra_calendar import easter_sunday, expected_sessions  # noqa: E402
from yahoo_chart import normalize_float32, parse_chart_json  # noqa: E402

FIX = ROOT / "tests" / "fixtures"
ENR = (FIX / "enr_sample_chart.json").read_text()
DAXK = (FIX / "daxk_sample_chart.json").read_text()


# Parsing et calendrier
def test_parse_keeps_raw_values_and_nulls():
    df, ev, meta = parse_chart_json(ENR)
    assert len(df) == 42 and meta["symbol"] == "ENR.DE" and meta["currency"] == "EUR"
    assert df["close"].isna().sum() == 1 and df["adj_close"].isna().sum() == 1  # 26/11/2026 incomplète
    assert df.loc[0, "close"] == 18.96500015258789  # artefact float32 non modifié
    assert str(df["date"].iloc[-1].date()) == "2026-11-26"
    assert list(ev["ex_date"].dt.strftime("%Y-%m-%d")) == ["2022-02-25", "2026-02-27"]


def test_float32_normalization():
    assert normalize_float32(18.96500015258789) == 18.965
    assert normalize_float32(116.76000213623047) == 116.76
    assert normalize_float32(6433.580078125) == 6433.58
    assert np.isnan(normalize_float32(float("nan")))


def test_easter_and_xetra_holidays():
    assert easter_sunday(2023) == date(2023, 4, 9) and easter_sunday(2026) == date(2026, 4, 5)
    s = expected_sessions(date(2023, 4, 3), date(2023, 4, 14))
    days = {d.date() for d in s}
    assert date(2023, 4, 7) not in days and date(2023, 4, 10) not in days  # Vendredi saint, lundi de Pâques
    assert len(days) == 8


def test_parse_rejects_malformed_payloads():
    bad = json.loads(ENR)
    bad["chart"]["result"][0]["indicators"]["quote"][0]["close"].pop()
    with pytest.raises(ValueError):
        parse_chart_json(json.dumps(bad))
    with pytest.raises(ValueError):
        parse_chart_json(json.dumps({"chart": {"result": None, "error": {"code": "Not Found"}}}))


# Règles d'audit
@pytest.fixture(scope="module")
def py_audit():
    return {"siemens_energy": A.audit_instrument("siemens_energy", ENR, "2026-11-27T07:18:00+00:00"),
            "dax_price": A.audit_instrument("dax_price", DAXK, "2026-11-27T07:18:00+00:00")}


def test_incomplete_session_is_excluded_not_filled(py_audit):
    rep = py_audit["siemens_energy"]["report"]
    assert [r["date"] for r in rep["integrity"]["partial_rows_close_null"]] == ["2026-11-26"]
    v = py_audit["siemens_energy"]["validated"]
    assert str(v["date"].max().date()) == "2026-11-25" and v["close"].notna().all()
    assert rep["last_bar"]["last_valid_session_may_be_partial"] is False


def test_dividend_adjustment_follows_crsp(py_audit):
    steps = py_audit["siemens_energy"]["report"]["adjustment"]["factor_steps"]
    assert [s["date"] for s in steps] == ["2022-02-25", "2026-02-27"]
    assert all(s["abs_diff"] < 1e-6 for s in steps)
    assert py_audit["siemens_energy"]["report"]["adjustment"]["events_without_factor_step"] == []


def test_crash_day_is_flagged_not_removed(py_audit):
    v = py_audit["siemens_energy"]["validated"]
    row = v[v["date"] == "2023-06-23"].iloc[0]
    assert row["ret_flag"] and abs(row["ret_simple_close"] - (14.65 / 23.38 - 1)) < 1e-12
    assert len(v) == 41


def test_ohlc_violation_detected():
    bad = json.loads(ENR)
    bad["chart"]["result"][0]["indicators"]["quote"][0]["high"][3] = 1.0  # plus haut inférieur au plus bas
    rep = A.audit_instrument("x", json.dumps(bad))["report"]
    assert rep["ohlc"]["violations_per_rule"]["high_ge_low"] == 1


def test_ewma_has_no_lookahead():
    r = pd.Series(np.r_[np.full(30, 0.01), 0.5, np.full(5, 0.01)])
    s = A.ewma_sigma(r)
    assert s.iloc[30] == pytest.approx(s.iloc[29] * 0 + s.iloc[30])  # défini
    assert s.iloc[30] < 0.02  # le choc de 0,5 n'entre pas dans son propre sigma
    assert s.iloc[31] > 0.1


# Implémentation Python contre navigateur (JS)
def run_js():
    code = f"""
const v = require({json.dumps(str(ROOT / 'scripts' / 'browser_audit.js'))});
const fs = require('fs');
const out = v.auditAll({{
  siemens_energy: {{text: fs.readFileSync({json.dumps(str(FIX / 'enr_sample_chart.json'))}, 'utf8'), retrieved_at_utc: '2026-11-27T07:18:00Z'}},
  dax_price: {{text: fs.readFileSync({json.dumps(str(FIX / 'daxk_sample_chart.json'))}, 'utf8'), retrieved_at_utc: '2026-11-27T07:18:00Z'}}
}});
console.log(JSON.stringify({{report: out.report, flags: out.flags}}));
"""
    res = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def test_js_matches_python(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "siemens_energy_raw.json").write_text(ENR)
    (raw / "dax_price_raw.json").write_text(DAXK)
    py = A.run(raw, tmp_path)
    js = run_js()
    for slug in ("siemens_energy", "dax_price"):
        p, j = py["report"]["instruments"][slug], js["report"]["instruments"][slug]
        assert p["schema"]["rows"] == j["schema"]["rows"]
        assert p["schema"]["missing_per_column"]["close"] == j["schema"]["missing_per_column"]["close"]
        assert p["integrity"]["phantom_rows_all_null"] == j["integrity"]["phantom_rows_all_null"]
        assert [r["date"] for r in p["integrity"]["partial_rows_close_null"]] == [r["date"] for r in j["integrity"]["partial_rows_close_null"]]
        assert p["calendar"]["missing_sessions"] == j["calendar"]["missing_sessions"]
        assert p["ohlc"]["violations_per_rule"] == j["ohlc"]["violations_per_rule"]
        assert p["numeric"] == j["numeric"]
        for k in ("n", "flagged_returns", "flagged_gaps", "volume_spikes", "multi_session_returns"):
            assert p["returns"][k] == j["returns"][k], (slug, k)
        for k in ("mean_daily", "std_daily", "skew", "excess_kurtosis"):
            assert p["returns"][k] == pytest.approx(j["returns"][k], rel=1e-9), (slug, k)
        assert [(s["date"], round(s["implied_ratio"], 12)) for s in p["adjustment"]["factor_steps"]] == \
               [(s["date"], round(s["implied_ratio"], 12)) for s in j["adjustment"]["factor_steps"]]
    pa, ja = py["report"]["alignment"]["price_vs_dax_price_index"], js["report"]["alignment"]["price_vs_dax_price_index"]
    assert pa["aligned_returns"] == ja["aligned_returns"]
    assert pa["corr_daily_log_returns"] == pytest.approx(ja["corr_daily_log_returns"], rel=1e-9)
    assert pa["beta_full_sample_ols"] == pytest.approx(ja["beta_full_sample_ols"], rel=1e-9)
    pf = py["flags"].assign(date=py["flags"]["date"].dt.strftime("%Y-%m-%d"))
    def key(rows):
        return sorted((r["slug"], r["date"], r["check"],
                       r.get("suggested_label") if isinstance(r.get("suggested_label"), str) else None) for r in rows)

    assert key(pf.to_dict("records")) == key(js["flags"])


def test_unpack_transfer_bundle_roundtrip(tmp_path, monkeypatch):
    """Même format que l'archive gist produite dans le navigateur."""
    import base64
    import gzip
    import hashlib

    import unpack_transfer_bundle as U
    files = {}
    for name, text in {"yahoo/siemens_energy_raw.json": ENR, "yahoo/dax_price_index_raw.json": DAXK}.items():
        files[name] = {"symbol": json.loads(text)["chart"]["result"][0]["meta"]["symbol"], "sha256": hashlib.sha256(text.encode()).hexdigest(),
                       "bytes": len(text), "retrieved_at_utc": "2026-11-27T07:36:00Z", "content": text}
    plain = json.dumps({"files": files}).encode()
    transfer = {"plain_sha256": hashlib.sha256(plain).hexdigest(), "b64": base64.b64encode(gzip.compress(plain)).decode()}
    src = tmp_path / "t.json"
    src.write_text(json.dumps(transfer))
    monkeypatch.setattr(U, "ROOT", tmp_path)
    U.main(str(src))
    out = tmp_path / "raw" / "yahoo" / U.RUN_ID
    assert (out / "siemens_energy_raw.json").read_text() == ENR
    with pytest.raises(FileExistsError):
        U.main(str(src))  # n'écrase jamais une exécution restaurée


def test_download_saves_raw_with_metadata_and_retries(tmp_path, monkeypatch):
    """Réseau simulé avec la vraie réponse : un 429, puis succès."""
    import data_download as D

    class Resp:
        def __init__(self, status, text=""):
            self.status_code, self.text, self.url = status, text, "https://query2.finance.yahoo.com/v8/finance/chart/ENR.DE?..."
        def raise_for_status(self):
            if self.status_code >= 400:
                raise D.requests.HTTPError(str(self.status_code))

    calls = iter([Resp(429), Resp(200, ENR)])
    monkeypatch.setattr(D.requests, "get", lambda *a, **k: next(calls))
    monkeypatch.setattr(D.time, "sleep", lambda s: None)
    text, meta = D.fetch_chart("ENR.DE", "2020-01-01", None)
    assert meta["params"]["includeAdjustedClose"] == "true" and meta["params"]["period1"] == "1577836800"
    D.save_run("siemens_energy", text, meta, tmp_path)
    saved = json.loads((tmp_path / "siemens_energy_raw.meta.json").read_text())
    assert saved["rows"] == 42 and saved["sha256"] == meta["sha256"]
    assert (tmp_path / "siemens_energy_raw.json").read_text() == ENR
    assert (tmp_path / "siemens_energy_raw.parquet").exists()
    with pytest.raises(FileExistsError):
        D.save_run("siemens_energy", text, meta, tmp_path)

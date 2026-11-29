"""Acquisition reproductible des données de marché quotidiennes de VOLTA (phase 1).

Source principale : API chart v8 de Yahoo Finance (non officielle, sans clé, usage personnel).
Chaque exécution écrit dans un nouveau dossier horodaté et n'écrase jamais les données brutes antérieures :

    raw/yahoo/<run_id>/<slug>_raw.json        octets exacts de la réponse
    raw/yahoo/<run_id>/<slug>_raw.meta.json   URL, paramètres, heure de récupération, SHA-256, tailles
    raw/yahoo/<run_id>/<slug>_raw.csv         lignes parsées, valeurs inchangées (valeurs nulles conservées)
    raw/yahoo/<run_id>/<slug>_events.csv      dividendes / divisions d'actions tels que livrés
    raw/yahoo/<run_id>/<slug>_raw.parquet     identique au CSV (si pyarrow est installé)

Usage :
    python scripts/data_download.py                       # instruments par défaut, historique complet
    python scripts/data_download.py --instrument siemens_energy=ENR.DE --start 2020-09-01
    python scripts/data_download.py --engine yfinance     # recoupement via yfinance

La validation et le nettoyage ne sont volontairement PAS faits ici (voir data_audit.py).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from yahoo_chart import parse_chart_json  # noqa: E402

LOG = logging.getLogger("volta.download")
ROOT = Path(__file__).resolve().parents[1]
CHART_URL = "https://query2.finance.yahoo.com/v8/finance/chart/{symbol}"
DEFAULT_INSTRUMENTS = {
    "siemens_energy": "ENR.DE",   # Siemens Energy AG, Xetra, EUR (ISIN DE000ENER6Y0)
    "dax": "^GDAXI",              # DAX de performance (rendement total), nom Yahoo « DAX P »
    "dax_price": "^GDAXIP",       # DAX prix (Kursindex), nom Yahoo « DAX K »
}
HEADERS = {"User-Agent": "Mozilla/5.0 (VOLTA research; +https://github.com/fatma2708)", "Accept": "application/json"}


def to_epoch(d: str | None, default: int) -> int:
    if not d:
        return default
    return int(datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())


def fetch_chart(symbol: str, start: str | None, end: str | None, retries: int = 4, timeout: int = 30) -> tuple[str, dict]:
    """Télécharge une réponse chart, avec relances à attente exponentielle sur 429 / 5xx / erreurs réseau."""
    params = {
        "period1": str(to_epoch(start, 0)),
        "period2": str(to_epoch(end, 9_999_999_999)),
        "interval": "1d",
        "events": "div,split",          # opérations sur titres nécessaires pour auditer adj_close
        "includeAdjustedClose": "true",  # explicite : on veut À LA FOIS close et adj_close
    }
    url = CHART_URL.format(symbol=requests.utils.quote(symbol, safe=""))
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            retrieved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            resp = requests.get(url, params=params, headers=HEADERS, timeout=timeout)
            if resp.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {resp.status_code}", response=resp)
            resp.raise_for_status()
            text = resp.text
            parse_chart_json(text)  # échouer tout de suite sur une réponse mal formée
            meta = {
                "provider": "Yahoo Finance (unofficial chart API v8)",
                "symbol": symbol, "endpoint": CHART_URL, "url": resp.url, "params": params,
                "http_status": resp.status_code, "retrieved_at_utc": retrieved_at,
                "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "bytes": len(text.encode("utf-8")),
                "engine": "requests", "python": platform.python_version(), "requests": requests.__version__,
            }
            return text, meta
        except (requests.RequestException, ValueError) as err:
            last_err = err
            wait = 2 ** attempt
            LOG.warning("%s : tentative %d/%d échouée : %s (nouvel essai dans %s s)", symbol, attempt, retries, err, wait)
            time.sleep(wait)
    raise RuntimeError(f"Impossible de télécharger {symbol} après {retries} tentatives : {last_err}")


def fetch_yfinance(symbol: str, start: str | None, end: str | None) -> pd.DataFrame:
    """Moteur secondaire pour les recoupements. Réglages explicites : pas d'auto-ajustement, pas de réparation silencieuse."""
    import yfinance as yf

    hist = yf.Ticker(symbol).history(start=start or "1980-01-01", end=end, interval="1d",
                                     auto_adjust=False, actions=True, repair=False)
    hist.index = hist.index.tz_convert("Europe/Berlin").tz_localize(None).normalize()
    return hist.rename_axis("date").reset_index()


def save_run(slug: str, text: str, meta: dict, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = out_dir / f"{slug}_raw"
    for path in (stem.with_suffix(".json"), stem.with_suffix(".csv")):
        if path.exists():
            raise FileExistsError(f"Refus d'écraser le fichier brut {path}")
    stem.with_suffix(".json").write_text(text, encoding="utf-8")
    prices, events, ymeta = parse_chart_json(text)
    meta = {**meta, "rows": len(prices), "columns": list(prices.columns),
            "first_date": str(prices["date"].min().date()), "last_date": str(prices["date"].max().date()),
            "yahoo_meta": {k: ymeta.get(k) for k in ("symbol", "longName", "fullExchangeName", "currency",
                                                       "instrumentType", "exchangeTimezoneName", "firstTradeDate")}}
    (out_dir / f"{slug}_raw.meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    prices.to_csv(stem.with_suffix(".csv"), index=False, date_format="%Y-%m-%d", float_format="%.17g")
    events.to_csv(out_dir / f"{slug}_events.csv", index=False, date_format="%Y-%m-%d")
    try:
        prices.to_parquet(stem.with_suffix(".parquet"), index=False)
    except ImportError:
        LOG.info("pyarrow non installé : Parquet ignoré")
    LOG.info("%s : %d lignes %s -> %s, sha256=%s", slug, len(prices), meta["first_date"], meta["last_date"], meta["sha256"][:12])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--instrument", action="append", metavar="SLUG=SYMBOL",
                    help="Instrument à télécharger (option répétable). Par défaut : Siemens Energy, DAX rendement total, DAX prix.")
    ap.add_argument("--start", help="AAAA-MM-JJ (par défaut : plus ancienne date disponible)")
    ap.add_argument("--end", help="AAAA-MM-JJ, exclue (par défaut : aujourd'hui)")
    ap.add_argument("--engine", choices=["requests", "yfinance"], default="requests")
    ap.add_argument("--out", type=Path, default=ROOT / "raw" / "yahoo")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    instruments = dict(DEFAULT_INSTRUMENTS)
    if args.instrument:
        instruments = dict(item.split("=", 1) for item in args.instrument)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = args.out / run_id
    failures = 0
    for slug, symbol in instruments.items():
        try:
            if args.engine == "yfinance":
                out_dir.mkdir(parents=True, exist_ok=True)
                df = fetch_yfinance(symbol, args.start, args.end)
                df.to_csv(out_dir / f"{slug}_yfinance.csv", index=False, date_format="%Y-%m-%d")
                LOG.info("%s via yfinance : %d lignes", slug, len(df))
            else:
                text, meta = fetch_chart(symbol, args.start, args.end)
                save_run(slug, text, meta, out_dir)
        except Exception as err:  # continuer avec les autres instruments, rapport à la fin
            failures += 1
            LOG.error("%s (%s) en échec : %s", slug, symbol, err)
    LOG.info("Exécution %s terminée avec %d échec(s). Sortie : %s", run_id, failures, out_dir)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

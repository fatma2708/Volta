"""Diagnostics statistiques + figures. Les décisions de modélisation n'utilisent que la période de développement ;
l'échantillon complet sert à la description, jamais au choix des modèles.

Lancement : PYTHONPATH=src python scripts/run_diagnostics.py
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402
from statsmodels.tsa.stattools import acf  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from volta import diagnostics  # noqa: E402
from volta.config import CFG, DATA_OUT, REPORTS  # noqa: E402
from volta.data import build_panel, write_json  # noqa: E402

BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"   # couleurs catégorielles validées 1 à 4
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"


def style(ax, title, ylabel=None):
    ax.set_title(title, loc="left", fontsize=11, color=INK, fontweight="bold")
    if ylabel:
        ax.set_ylabel(ylabel, color=INK2, fontsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.tick_params(colors=INK2, labelsize=8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)


def main() -> None:
    t = pd.read_parquet(DATA_OUT / "features.parquet")
    test_start = pd.Timestamp(CFG.test_start)
    dev = t.index < test_start
    price = pd.read_parquet(Path(__file__).resolve().parents[2] / "data-research/validated/siemens_energy_validated.parquet").set_index("date")["close"]
    panel, _ = build_panel()
    rb = np.log(panel["bench_tr"]).diff()
    out = {}
    for name, mask in (("development_period", dev), ("full_sample_descriptive_only", np.ones(len(t), bool))):
        s = t[mask]
        out[name] = diagnostics.run(s["ret_1d"], np.log(s["vol_gk_21"]), np.log(price.reindex(s.index)), rb)
    corr = t.loc[dev, [c for c in t.columns if not c.startswith("y_") and c != "split"]].corr().abs()
    pairs = [(a, b, float(corr.loc[a, b])) for i, a in enumerate(corr.columns) for b in corr.columns[i + 1:] if corr.loc[a, b] > 0.95]
    out["feature_redundancy"] = {"pairs_abs_corr_gt_0.95": len(pairs), "examples": sorted(pairs, key=lambda x: -x[2])[:10]}
    write_json(out, REPORTS / "diagnostics.json")
    figures(t, price, test_start)
    d = out["development_period"]
    print({"stationarity": {k: v["verdict"] for k, v in d["stationarity"].items()}, "arch_lm_p": d["arch_lm_5"]["p"],
           "lb_sq_p": d["ljung_box"]["squared_returns"], "dist": d["distribution"], "persistence": d["vol_persistence_acf_log_vol"],
           "leverage": d["leverage_effect_corr_r_t_vs_abs_r_t+1"], "redundant_pairs": len(pairs)})


def figures(t: pd.DataFrame, price: pd.Series, test_start: pd.Timestamp) -> None:
    fig_dir = REPORTS / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True, gridspec_kw={"height_ratios": [2, 1]})
    axes[0].plot(price.index, price, color=BLUE, lw=1.5)
    style(axes[0], "Cours de clôture de Siemens Energy (EUR, non ajusté)", "EUR")
    axes[1].fill_between(t.index, t["drawdown_price"] * 100, 0, color=ORANGE, alpha=0.35, lw=0)
    axes[1].plot(t.index, t["drawdown_price"] * 100, color=ORANGE, lw=1)
    style(axes[1], "Baisse depuis le plus haut atteint (%)", "%")
    for ax in axes:
        ax.axvline(test_start, color=INK2, lw=1, ls="--")
    axes[0].text(test_start, axes[0].get_ylim()[1] * 0.95, "  période de test", color=INK2, fontsize=8, va="top")
    fig.tight_layout(); fig.savefig(fig_dir / "price_drawdown.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 4.5))
    for col, colr, lab in (("vol_cc_21", BLUE, "Clôture à clôture 21 j"), ("vol_yz_21", AQUA, "Yang-Zhang 21 j"),
                           ("vol_gk_21", YELLOW, "Garman-Klass 21 j (sans la nuit)"), ("bench_vol_cc_21", ORANGE, "DAX clôture à clôture 21 j")):
        ax.plot(t.index, t[col] * 100, color=colr, lw=1.4, label=lab)
    ax.axvline(test_start, color=INK2, lw=1, ls="--")
    style(ax, "Volatilité réalisée annualisée (%) : Siemens Energy face au DAX", "% annualisé")
    ax.legend(frameon=False, fontsize=8, ncol=2, labelcolor=INK)
    fig.tight_layout(); fig.savefig(fig_dir / "volatility_estimators.png", dpi=150); plt.close(fig)

    r = t.loc[t.index < test_start, "ret_1d"].dropna()
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
    band = 1.96 / np.sqrt(len(r))
    for ax, series, title, colr in ((axes[0], r, "Autocorrélation des rendements", BLUE), (axes[1], r**2, "Autocorrélation des rendements au carré", ORANGE)):
        a = acf(series, nlags=30)[1:]
        ax.bar(range(1, 31), a, color=colr, width=0.6, zorder=2)
        ax.axhspan(-band, band, color=GRID, alpha=0.8, lw=0, zorder=0)  # zone non significative à 95 %
        style(ax, title + "\n(période de développement)")
        ax.set_xlabel("retard (séances)", color=INK2, fontsize=9)
    fig.tight_layout(); fig.savefig(fig_dir / "acf_returns.png", dpi=150); plt.close(fig)

    z = ((r - r.mean()) / r.std()).sort_values()
    q = stats.norm.ppf((np.arange(1, len(z) + 1) - 0.5) / len(z))
    fig, ax = plt.subplots(figsize=(5, 5))
    ax.scatter(q, z, s=8, color=BLUE, label="rendements quotidiens standardisés")
    lim = [min(q.min(), z.min()), max(q.max(), z.max())]
    ax.plot(lim, lim, color=INK2, lw=1, ls="--", label="loi normale")
    style(ax, "Diagramme Q-Q face à la loi normale (période de développement)", "quantile observé")
    ax.set_xlabel("quantile de la loi normale", color=INK2, fontsize=9)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(fig_dir / "qq_returns.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    main()

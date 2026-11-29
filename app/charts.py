"""Graphiques Plotly du dashboard.

Une seule grammaire visuelle : traits fins, grille discrète, un seul axe vertical par panneau,
nombres et dates à la française. Les figures sont construites une fois par jeu de réglages
puis réutilisées (voir `cached`), car leur construction coûte plus cher que leur affichage.
"""
from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

import formatting as F
from settings import AMBER, BAD, BLUE, CARD, EVENT_LABELS, INK, INK_SOFT, LINE, MUTED, ORANGE, SHOCK_K, TEAL, TRADING_DAYS

PLOTLY_CONFIG = {"displayModeBar": False, "responsive": True}
FONT = dict(family="Inter, -apple-system, 'Segoe UI', Roboto, sans-serif", size=12, color=INK)
GRID = "#ececec"
DATE_TICKS = [dict(dtickrange=[None, "M1"], value="%d/%m/%y"), dict(dtickrange=["M1", "M12"], value="%m/%Y"),
              dict(dtickrange=["M12", None], value="%Y")]

_CACHE: dict[tuple, go.Figure] = {}


def cached(key: tuple, build: Callable[[], go.Figure]) -> go.Figure:
    """Renvoie la figure déjà construite pour cette clé, ou la construit une fois.

    La clé contient le nom du graphique et les réglages : 24 combinaisons au plus, donc un cache borné.
    Les figures ne sont jamais modifiées après construction, elles peuvent être partagées entre sessions.
    """
    fig = _CACHE.get(key)
    if fig is None:
        fig = _CACHE[key] = build()
    return fig


def _style(fig: go.Figure, height: int, legend: bool = True, dates: bool = True) -> go.Figure:
    """Style commun : fond blanc, grille horizontale légère, légende en haut, séparateurs français."""
    fig.update_layout(template="plotly_white", height=height, font=FONT, paper_bgcolor=CARD, plot_bgcolor=CARD,
                      separators=", ", margin=dict(l=8, r=8, t=40 if legend or dates else 12, b=8), hovermode="x unified",
                      hoverlabel=dict(bgcolor=CARD, bordercolor=LINE, font=dict(size=12, color=INK)),
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, bgcolor="rgba(0,0,0,0)"),
                      showlegend=legend)
    fig.update_xaxes(showgrid=False, linecolor=LINE, tickfont=dict(color=INK_SOFT, size=11))
    if dates:
        fig.update_xaxes(tickformatstops=DATE_TICKS, hoverformat="%d/%m/%Y")
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=LINE, tickfont=dict(color=INK_SOFT, size=11))
    return fig


def _range_buttons(fig: go.Figure, **where) -> None:
    """Boutons de zoom temporel 1A, 3A, 5A, Max, en haut à droite du graphique."""
    buttons = [dict(count=n, label=f"{n}A", step="year", stepmode="backward") for n in (1, 3, 5)]
    buttons.append(dict(step="all", label="Max"))
    fig.update_xaxes(rangeselector=dict(buttons=buttons, x=1, xanchor="right", y=1.02, yanchor="bottom", bgcolor=CARD,
                                        activecolor="#ecf1ff", bordercolor=LINE, borderwidth=1, font=dict(size=11, color=INK)),
                     **where)


def _end_label(fig: go.Figure, s: pd.Series, color: str) -> None:
    """Écrit la valeur du dernier point au bout de la courbe."""
    s = s.dropna()
    fig.add_annotation(x=s.index[-1], y=s.iloc[-1] * 100, text=f"<b>{F.pct(s.iloc[-1])}</b>", showarrow=False,
                       xanchor="left", xshift=6, font=dict(color=color, size=11))


def _percent_axis(fig: go.Figure, from_zero: bool = True, **where) -> None:
    fig.update_yaxes(ticksuffix=" %", rangemode="tozero" if from_zero else "normal", **where)


# Onglet « Historique »

def volatility_history(d: pd.DataFrame, window: int, bench_vol: pd.Series, bands: tuple[float, float, float]) -> go.Figure:
    """Volatilité du titre (clôture à clôture, Yang-Zhang, EWMA) et de l'indice.

    bands = (10e percentile, médiane, 90e percentile) de la période : zone grise et trait médian.
    Les événements vérifiés sont annotés au pic de volatilité qui les suit.
    """
    low, median, high = bands
    fig = go.Figure()
    fig.add_hrect(y0=low * 100, y1=high * 100, fillcolor=MUTED, opacity=0.9, line_width=0, layer="below")
    fig.add_hline(y=median * 100, line=dict(color="#c9c9c9", width=1, dash="dot"), layer="below")
    fig.add_trace(go.Scatter(x=bench_vol.index, y=bench_vol * 100, name=f"DAX {window} j", line=dict(color=ORANGE, width=1.5),
                             hovertemplate="%{y:.1f} %"))
    fig.add_trace(go.Scatter(x=d.index, y=d["vol_ewma"] * 100, name="EWMA (λ = 0,94)", line=dict(color=AMBER, width=1.2),
                             hovertemplate="%{y:.1f} %", visible="legendonly"))
    fig.add_trace(go.Scatter(x=d.index, y=d[f"vol_yz_{window}"] * 100, name=f"Yang-Zhang {window} j",
                             line=dict(color=TEAL, width=1.5), hovertemplate="%{y:.1f} %"))
    fig.add_trace(go.Scatter(x=d.index, y=d[f"vol_cc_{window}"] * 100, name=f"Clôture à clôture {window} j",
                             line=dict(color=BLUE, width=2), hovertemplate="%{y:.1f} %"))
    s = d[f"vol_cc_{window}"].dropna()
    for day, label in EVENT_LABELS.items():
        ts = pd.Timestamp(day)
        if s.index[0] <= ts <= s.index[-1]:
            after = s.loc[ts:].iloc[:window]
            fig.add_annotation(x=after.idxmax(), y=after.max() * 100, text=label, showarrow=True, arrowhead=0,
                               arrowcolor=INK_SOFT, ax=-10, ay=-28, xanchor="right", font=dict(size=11, color=INK),
                               bgcolor="rgba(255,255,255,0.85)")
    _end_label(fig, s, BLUE)
    _end_label(fig, bench_vol, ORANGE)
    _style(fig, 410)
    _percent_axis(fig)
    _range_buttons(fig)
    return fig


def price_and_drawdown(d: pd.DataFrame) -> go.Figure:
    """Deux panneaux empilés, jamais deux axes sur un même panneau : cours, puis baisse depuis le plus haut."""
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.62, 0.38], vertical_spacing=0.08)
    fig.add_trace(go.Scatter(x=d.index, y=d["close_raw"], name="Cours (€)", line=dict(color=BLUE, width=1.75),
                             hovertemplate="%{y:.2f} €"), 1, 1)
    dd = d["drawdown_price"] * 100
    fig.add_trace(go.Scatter(x=d.index, y=dd, name="Baisse depuis le plus haut", fill="tozeroy",
                             fillcolor="rgba(244,114,48,0.14)", line=dict(color=ORANGE, width=1.3),
                             hovertemplate="%{y:.1f} %"), 2, 1)
    trough = dd.idxmin()
    fig.add_annotation(x=trough, y=dd.min(), text=f"{F.pct(dd.min() / 100)} ({F.date(trough)})", showarrow=False,
                       yshift=-10, font=dict(size=10, color=ORANGE), row=2, col=1)
    _style(fig, 320, legend=False)
    fig.update_yaxes(ticksuffix=" €", row=1, col=1)
    fig.update_yaxes(ticksuffix=" %", row=2, col=1)
    _range_buttons(fig, row=1, col=1)
    return fig


def shocks(d: pd.DataFrame, is_shock: pd.Series) -> go.Figure:
    """Rendements quotidiens avec le seuil ±k σ (EWMA de la veille) et les jours de choc en rouge."""
    r = np.expm1(d["ret_1d"]) * 100
    band = SHOCK_K * d["vol_ewma"].shift(1) / np.sqrt(TRADING_DAYS) * 100
    hit = is_shock.reindex(d.index, fill_value=False)
    fig = go.Figure(go.Bar(x=d.index, y=r, name="rendement du jour", marker=dict(color="#9dc8f7"),
                           hovertemplate="%{y:.2f} %<extra></extra>"))
    for sign in (1, -1):
        fig.add_trace(go.Scatter(x=d.index, y=sign * band, name=f"±{SHOCK_K} σ de la veille", showlegend=sign == 1,
                                 line=dict(color=INK_SOFT, width=1), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=d.index[hit], y=r[hit], mode="markers", name="jour de choc",
                             marker=dict(color=BAD, size=7, line=dict(color=CARD, width=1.2)),
                             hovertemplate="%{x|%d/%m/%Y} : %{y:.2f} %<extra>choc</extra>"))
    _style(fig, 320)
    fig.update_layout(bargap=0)
    fig.update_yaxes(ticksuffix=" %")
    _range_buttons(fig)
    return fig


# Onglet « Est-ce anormal ? »

def distribution(values: pd.Series, today: float, percentile: float) -> go.Figure:
    """Histogramme des volatilités de la période, avec la valeur du jour."""
    fig = go.Figure(go.Histogram(x=values * 100, nbinsx=50, opacity=0.85, marker=dict(color=BLUE, line=dict(color=CARD, width=1)),
                                 hovertemplate="%{x:.0f} % : %{y} séances<extra></extra>"))
    fig.add_vline(x=today * 100, line=dict(color=BAD, width=2))
    fig.add_annotation(x=today * 100, y=1, yref="paper", xanchor="left", xshift=6, yanchor="top", align="left", showarrow=False,
                       text=f"<b>aujourd'hui {F.pct(today)}</b><br>plus haut que {F.pct(percentile, 0)} des séances",
                       font=dict(size=11, color=BAD))
    _style(fig, 320, legend=False, dates=False)
    fig.update_layout(hovermode="closest", bargap=0.02, margin=dict(t=12))
    fig.update_xaxes(ticksuffix=" %", title=dict(text="volatilité annualisée", font=dict(size=11, color=INK_SOFT)))
    fig.update_yaxes(title=dict(text="nombre de séances", font=dict(size=11, color=INK_SOFT)))
    return fig


def volatility_cone(cone: pd.DataFrame) -> go.Figure:
    """Cône de volatilité : étendue min-max et quartiles de chaque fenêtre, avec le point du jour."""
    x = [f"{w} j" for w in cone.index]
    pct = cone * 100
    fig = go.Figure()
    for lo, hi, color, name in (("min", "max", "rgba(37,125,224,0.10)", "min-max"),
                                ("q25", "q75", "rgba(37,125,224,0.25)", "25e-75e percentile")):
        fig.add_trace(go.Scatter(x=x, y=pct[hi], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=x, y=pct[lo], mode="lines", fill="tonexty", fillcolor=color, line=dict(width=0), name=name,
                                 hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x, y=pct["median"], mode="lines", name="médiane",
                             line=dict(color=INK_SOFT, width=1.2, dash="dot"),
                             hovertemplate="%{x} : %{y:.1f} %<extra>médiane</extra>"))
    fig.add_trace(go.Scatter(x=x, y=pct["today"], name="aujourd'hui", mode="lines+markers+text",
                             line=dict(color=BAD, width=2), marker=dict(size=8),
                             text=[F.pct(v) for v in cone["today"]], textposition="top center",
                             textfont=dict(size=10, color=BAD), hovertemplate="%{x} : %{y:.1f} %<extra>aujourd'hui</extra>"))
    _style(fig, 320, dates=False)
    fig.update_layout(hovermode="closest")
    fig.update_xaxes(title=dict(text="fenêtre de calcul", font=dict(size=11, color=INK_SOFT)))
    fig.update_yaxes(ticksuffix=" %", type="log", tickvals=[5, 10, 20, 50, 100, 200, 400])
    return fig


def rolling_percentile(p: pd.Series, high: float, extreme: float) -> go.Figure:
    """Percentile de la volatilité 21 j calculé chaque jour sur le seul passé (fenêtre croissante)."""
    fig = go.Figure(go.Scatter(x=p.index, y=p * 100, line=dict(color=BLUE, width=1.4), name="percentile",
                               fill="tozeroy", fillcolor="rgba(37,125,224,0.08)", hovertemplate="%{y:.0f}e percentile"))
    for level, color, label in ((high, AMBER, "élevée"), (extreme, BAD, "extrême")):
        fig.add_hline(y=level * 100, line=dict(color=color, width=1, dash="dash"),
                      annotation=dict(text=f"{label} ({F.ordinal(round(level * 100))})", font=dict(size=10, color=color),
                                      xanchor="right", x=1, yanchor="bottom", bgcolor="rgba(255,255,255,0.85)"))
    _style(fig, 320, legend=False)
    fig.update_yaxes(range=[0, 101], ticksuffix="e")
    _range_buttons(fig)
    return fig


def volatility_with_levels(s: pd.Series, levels: dict) -> go.Figure:
    """Volatilité de la période avec ses repères (médiane, 80e et 95e percentiles)."""
    fig = go.Figure(go.Scatter(x=s.index, y=s * 100, line=dict(color=BLUE, width=1.6), name="volatilité",
                               hovertemplate="%{y:.1f} %"))
    for (label, value), color in zip(levels.items(), (INK_SOFT, AMBER, BAD)):
        fig.add_hline(y=value * 100, line=dict(color=color, width=1, dash="dash"),
                      annotation=dict(text=f"{label} {F.pct(value, 0)}", font=dict(size=10, color=color), xanchor="left", x=0))
    _style(fig, 300, legend=False)
    _percent_axis(fig)
    _range_buttons(fig)
    return fig


# Onglet « Comparaison DAX »

def lines(series: dict, height: int = 300, suffix: str = "", reference: float | None = None) -> go.Figure:
    """Plusieurs séries de même unité sur un même axe, avec une ligne de référence optionnelle."""
    fig = go.Figure()
    for (name, s), color in zip(series.items(), (BLUE, ORANGE, TEAL, AMBER)):
        fig.add_trace(go.Scatter(x=s.index, y=s, name=name, line=dict(color=color, width=1.6),
                                 hovertemplate="%{y:.2f}" + suffix))
    if reference is not None:
        fig.add_hline(y=reference, line=dict(color=INK_SOFT, width=1, dash="dot"))
    _style(fig, height)
    if suffix:
        fig.update_yaxes(ticksuffix=suffix)
    _range_buttons(fig)
    return fig


def returns_scatter(r: pd.Series, rb: pd.Series) -> go.Figure:
    """Rendements quotidiens du titre contre ceux de l'indice, avec la droite de régression (pente = bêta)."""
    df = pd.concat({"titre": r, "indice": rb}, axis=1).dropna() * 100
    beta, alpha = np.polyfit(df["indice"], df["titre"], 1)
    xs = np.linspace(df["indice"].min(), df["indice"].max(), 50)
    fig = go.Figure(go.Scattergl(x=df["indice"], y=df["titre"], mode="markers", name="séances",
                                 marker=dict(size=6, color=BLUE, opacity=0.45, line=dict(width=0)),
                                 customdata=[F.date(d) for d in df.index],
                                 hovertemplate="%{customdata}<br>DAX %{x:.2f} %, Siemens Energy %{y:.2f} %<extra></extra>"))
    fig.add_trace(go.Scatter(x=xs, y=alpha + beta * xs, line=dict(color=ORANGE, width=2), hoverinfo="skip",
                             name=f"régression, bêta {F.num(beta, 2)}"))
    _style(fig, 320, dates=False)
    fig.update_layout(hovermode="closest")
    fig.update_xaxes(ticksuffix=" %", showgrid=True, gridcolor=GRID,
                     title=dict(text="rendement quotidien du DAX", font=dict(size=11, color=INK_SOFT)))
    fig.update_yaxes(ticksuffix=" %", title=dict(text="rendement quotidien de Siemens Energy", font=dict(size=11, color=INK_SOFT)))
    return fig


# Onglet « Risque extrême »

def returns_vs_var(d: pd.DataFrame, var_column: str) -> go.Figure:
    """Rendements quotidiens, seuil de VaR connu la veille et dépassements en rouge."""
    r = np.expm1(d["ret_1d"]) * 100
    threshold = -d[var_column].shift(1) * 100      # la VaR d'un jour est calculée à la clôture de la veille
    exceeded = r < threshold
    fig = go.Figure(go.Bar(x=d.index, y=r, name="rendement du jour", marker=dict(color="#9dc8f7"),
                           hovertemplate="%{y:.2f} %<extra></extra>"))
    fig.add_trace(go.Scatter(x=d.index, y=threshold, name="−VaR 99 % (simulation historique filtrée)",
                             line=dict(color=ORANGE, width=1.6), hovertemplate="%{y:.2f} %"))
    fig.add_trace(go.Scatter(x=d.index[exceeded], y=r[exceeded], mode="markers", name="dépassement",
                             marker=dict(color=BAD, size=8, line=dict(color=CARD, width=1.5)),
                             hovertemplate="%{y:.2f} %<extra>dépassement</extra>"))
    _style(fig, 340)
    fig.update_layout(bargap=0)
    fig.update_yaxes(ticksuffix=" %")
    _range_buttons(fig)
    return fig


# Onglet « Prévisions »

def forecast(history: pd.Series, ewma: float, gjr_path: list[float], last_date: pd.Timestamp, log_error: float) -> go.Figure:
    """Volatilité réalisée récente, trajectoire GJR-GARCH avec sa marge d'erreur typique, et EWMA (plate)."""
    future = pd.bdate_range(last_date + pd.offsets.BDay(1), periods=len(gjr_path))
    path = np.asarray(gjr_path) * 100
    upper, lower = path * np.exp(log_error), path * np.exp(-log_error)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=history.index, y=history * 100, name="volatilité réalisée 21 j", line=dict(color=INK, width=1.6),
                             hovertemplate="%{y:.1f} %"))
    fig.add_trace(go.Scatter(x=list(future) + list(future[::-1]), y=list(upper) + list(lower[::-1]), fill="toself",
                             fillcolor="rgba(244,114,48,0.12)", line=dict(width=0), name="marge d'erreur typique",
                             hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=future, y=path, name="trajectoire GJR-GARCH-t", line=dict(color=ORANGE, width=2),
                             hovertemplate="%{y:.1f} %"))
    fig.add_trace(go.Scatter(x=[last_date, future[-1]], y=[ewma * 100] * 2, name="EWMA (constante)",
                             line=dict(color=BLUE, width=2, dash="dash"), hovertemplate="%{y:.1f} %"))
    fig.add_vline(x=last_date, line=dict(color=INK_SOFT, width=1, dash="dot"))
    _style(fig, 360)
    _percent_axis(fig)
    return fig

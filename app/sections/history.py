"""Onglet « Historique » : comment la volatilité a évolué, et quels jours l'ont fait bouger."""
from __future__ import annotations

import streamlit as st

import charts
import formatting as F
import metrics as M
from components import Cell, chart, table
from metrics import Context
from settings import SHOCK_K


def render(ctx: Context) -> None:
    """Courbe de volatilité, cours et baisse depuis le plus haut, jours de choc, plus fortes variations."""
    v = ctx.vol_period
    bands = (float(v.quantile(0.10)), float(v.median()), float(v.quantile(0.90)))
    with st.container(border=True):
        st.markdown(f"### Siemens Energy est {F.num(ctx.relative)} fois plus volatile que le DAX aujourd'hui")
        st.caption(f"Volatilité annualisée sur {ctx.window} séances. Zone grise : 10e à 90e percentile {ctx.period_text}, "
                   "pointillé : médiane. L'EWMA s'affiche en cliquant sur sa légende.")
        chart(("history", *ctx.key), lambda: charts.volatility_history(
            ctx.daily_period, ctx.window, M.last_n(ctx.bench_vol, ctx.period), bands))

    left, right = st.columns(2, gap="medium")
    with left, st.container(border=True):
        drawdown = float(ctx.daily["drawdown_price"].iloc[-1])
        st.markdown(f"### Le cours est {F.pct(abs(drawdown), 0)} sous son plus haut")
        st.caption("Cours de clôture en euros (non ajusté), puis baisse depuis le plus haut atteint.")
        chart(("drawdown", ctx.period), lambda: charts.price_and_drawdown(ctx.daily_period))
    with right, st.container(border=True):
        is_shock = M.shock_days(ctx.daily)
        n = int(M.last_n(is_shock, ctx.period).sum())
        st.markdown(f"### {n} jours de choc {ctx.period_text}")
        st.caption(f"Un jour de choc est un rendement supérieur, en valeur absolue, à {SHOCK_K} fois la volatilité "
                   "quotidienne EWMA connue la veille.")
        chart(("shocks", ctx.period), lambda: charts.shocks(ctx.daily_period, is_shock))

    with st.container(border=True):
        st.markdown("### Plus fortes variations quotidiennes depuis la cotation")
        st.caption("Classées par variation absolue. Une cause n'est indiquée que si elle a été vérifiée dans la presse.")
        rows = [[Cell(F.date(m["date"])),
                 Cell(F.pct(m["ret"], signed=True), "neg" if m["ret"] < 0 else "pos"),
                 Cell(F.pct(m["dax"], signed=True), "muted"),
                 Cell(m["cause"] or "mouvement confirmé par le volume, cause non vérifiée", "" if m["cause"] else "muted")]
                for m in ctx.snap["largest_moves"]]
        st.markdown(table([("Date", False), ("Siemens Energy", True), ("DAX le même jour", True), ("Cause", False)], rows),
                    unsafe_allow_html=True)

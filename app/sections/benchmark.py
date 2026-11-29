"""Onglet « Comparaison DAX » : risque propre au titre ou risque de marché ?"""
from __future__ import annotations

import streamlit as st

import charts
import formatting as F
import metrics as M
from components import chart
from metrics import Context


def render(ctx: Context) -> None:
    """Bêta et corrélation glissants, volatilité relative, nuage des rendements face au DAX."""
    beta_63, _ = M.rolling_beta_corr(ctx.r, ctx.rb, 63)
    unexplained = 1 - float(ctx.corr.iloc[-1]) ** 2
    st.markdown(f"### Sur un an, {F.pct(unexplained, 0)} de la variance quotidienne de Siemens Energy n'est pas expliquée "
                f"par le {ctx.benchmark}")
    left, right = st.columns(2, gap="medium")
    with left, st.container(border=True):
        st.markdown(f"### Bêta : {F.num(float(ctx.beta.iloc[-1]), 2)} sur un an")
        st.caption(f"Sensibilité au {ctx.benchmark}, glissante sur 63 et 252 séances. Pointillé : bêta = 1.")
        series = {"bêta 252 j": M.last_n(ctx.beta, ctx.period), "bêta 63 j": M.last_n(beta_63, ctx.period)}
        chart(("beta", ctx.benchmark, ctx.period), lambda: charts.lines(series, reference=1.0))
    with right, st.container(border=True):
        st.markdown(f"### Corrélation : {F.num(float(ctx.corr.iloc[-1]), 2)} sur un an")
        st.caption(f"Corrélation glissante des rendements quotidiens avec le {ctx.benchmark}, sur 252 séances (entre −1 et 1).")
        chart(("corr", ctx.benchmark, ctx.period),
              lambda: charts.lines({"corrélation 252 j": M.last_n(ctx.corr, ctx.period)}))

    left, right = st.columns(2, gap="medium")
    with left, st.container(border=True):
        st.markdown(f"### Volatilité relative : {F.num(ctx.relative)} fois aujourd'hui")
        st.caption(f"Volatilité {ctx.window} séances de Siemens Energy divisée par celle du {ctx.benchmark}")
        chart(("relative", *ctx.key), lambda: charts.lines({"volatilité relative": M.last_n(ctx.vol / ctx.bench_vol, ctx.period)},
                                                          suffix="×"))
    with right, st.container(border=True):
        st.markdown("### Rendements quotidiens face à l'indice")
        st.caption(f"Chaque point est une séance {ctx.period_text} ; la droite est la régression (pente = bêta)")
        chart(("scatter", ctx.benchmark, ctx.period),
              lambda: charts.returns_scatter(M.last_n(ctx.r, ctx.period), M.last_n(ctx.rb, ctx.period)))

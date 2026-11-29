"""Onglet « Est-ce anormal ? » : où se situe la volatilité du jour dans son historique."""
from __future__ import annotations

import streamlit as st

import charts
import formatting as F
import metrics as M
import settings as S
from components import chart, note
from metrics import Context


def render(ctx: Context) -> None:
    """Distribution historique, cône de volatilité, percentile glissant, repères et grille de lecture."""
    higher = int((ctx.vol_period > ctx.today).sum())
    last_high = M.last_time_at_least(ctx.vol)
    with st.container(border=True):
        st.markdown(f"### La volatilité {ctx.window} séances du jour ({F.pct(ctx.today)}) est "
                    f"{M.rank_text(ctx.vol_period)} {ctx.period_text}")
        when = (f"Dernière fois au moins aussi haute : {F.date(last_high)}." if last_high is not None
                else "Elle n'a jamais été aussi haute auparavant.")
        st.caption(f"{F.num(higher, 0)} séances sur {F.num(len(ctx.vol_period), 0)} {ctx.period_text} ont connu une "
                   f"volatilité plus élevée. {when}")
        chart(("distribution", *ctx.key), lambda: charts.distribution(ctx.vol_period, ctx.today, ctx.percentile))

    left, right = st.columns(2, gap="medium")
    with left, st.container(border=True):
        cone = M.volatility_cone(ctx.daily, ctx.period)
        above = [f"{w} j" for w, row in cone.iterrows() if row["today"] > row["q75"]]
        st.markdown("### Cône de volatilité")
        st.caption(f"Pour chaque fenêtre, étendue et quartiles {ctx.period_text}, avec la valeur du jour (échelle log). "
                   + (f"Au-dessus du 3e quartile : {', '.join(above)}." if above else "Aucune fenêtre au-dessus du 3e quartile."))
        chart(("cone", ctx.period), lambda: charts.volatility_cone(cone))
    with right, st.container(border=True):
        p = ctx.daily["vol21_pctile"].dropna()
        st.markdown(f"### Percentile au jour le jour : {F.ordinal(round(p.iloc[-1] * 100))} aujourd'hui")
        st.caption("Percentile de la volatilité 21 séances calculé chaque jour avec le seul passé disponible "
                   "(fenêtre croissante depuis la cotation, sans regard vers le futur).")
        chart(("pctile", ctx.period), lambda: charts.rolling_percentile(M.last_n(p, ctx.period), S.HIGH_PCT, S.EXTREME_PCT))

    left, right = st.columns([2, 1], gap="medium")
    with left, st.container(border=True):
        st.markdown("### La volatilité du jour face à ses repères")
        st.caption(f"Volatilité {ctx.window} séances, médiane, 80e et 95e percentiles {ctx.period_text}.")
        levels = {"médiane": float(ctx.vol_period.median()), "80e pct": float(ctx.vol_period.quantile(0.8)),
                  "95e pct": float(ctx.vol_period.quantile(0.95))}
        chart(("levels", *ctx.key), lambda: charts.volatility_with_levels(ctx.vol_period, levels))
    with right, st.container(border=True):
        st.markdown("### Comment lire")
        ref_col, ref_label = M.trend_reference(ctx.window)
        ref_vol = float(ctx.daily[ref_col].iloc[-1])
        ref_window = ref_col.rsplit("_", 1)[1]
        horizon = "l'année" if ref_window == "252" else "le semestre"
        direction = ("la tension est récente" if ctx.today > ref_vol
                     else f"la période récente est plus calme que {horizon}")
        st.markdown(note(
            f"<b>Niveau.</b> {F.pct(ctx.today)} contre une médiane de {F.pct(ctx.median)} {ctx.period_text} "
            f"(z = {F.signed(ctx.zscore, 1)}).<br><br>"
            f"<b>Direction.</b> La volatilité {ctx.window} séances vaut {F.num(ctx.today / ref_vol, 2)} fois celle sur "
            f"{ref_window} séances ({F.pct(ref_vol)}) : {direction}.<br><br>"
            f"<b>Contexte.</b> La volatilité de Siemens Energy est dominée par des sauts (résultats, prévisions, chocs "
            f"sectoriels). Ses rendements ont des queues très épaisses (loi de Student ajustée à "
            f"{F.num(ctx.snap['diagnostics']['t_dof'], 1)} degrés de liberté), d'où l'usage de percentiles plutôt que "
            f"de seuils tirés de la loi normale.<br><br>"
            f"<b>Seuils du verdict.</b> Extrême à partir du {F.ordinal(round(S.EXTREME_PCT * 100))} percentile, élevée "
            f"à partir du {F.ordinal(round(S.HIGH_PCT * 100))}, basse en dessous du {F.ordinal(round(S.LOW_PCT * 100))}."),
            unsafe_allow_html=True)

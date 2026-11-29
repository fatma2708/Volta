"""Composants visuels : feuille de style, petits blocs HTML (cartes, bandeau, tableaux, pastilles) et affichage des graphiques."""
from __future__ import annotations

import html
from dataclasses import dataclass

import numpy as np
import streamlit as st

import charts
from settings import BAD, BLUE, CARD, GOOD, INK, INK_SOFT, LINE, PAGE

CSS = f"""
<style>
html, body, .stApp, .stMarkdown, button, input, select {{ font-family: Inter, -apple-system, 'Segoe UI', Roboto, sans-serif !important; }}
.stApp {{ background: {PAGE}; }}
.block-container {{ padding-top: 1.6rem; padding-bottom: 1rem; max-width: 1400px; }}
header[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stToolbar"] {{ visibility: hidden; }}
[data-testid="stSidebar"] {{ background: {CARD}; border-right: 1px solid {LINE}; }}
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {{ font-size: 12px; font-weight: 500; color: {INK_SOFT}; }}
[data-testid="stMarkdownContainer"] h3 {{ font-size: 17px !important; font-weight: 600 !important; padding: 0 0 2px 0 !important; color: {INK}; }}
[data-testid="stCaptionContainer"] {{ font-size: 13px; color: {INK_SOFT}; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 26px; border-bottom: 1px solid {LINE}; }}
.stTabs [data-baseweb="tab"] {{ padding: 0 0 10px 0; font-size: 13px; font-weight: 500; color: {INK_SOFT}; }}
.stTabs [aria-selected="true"] {{ color: {INK}; }}
.stTabs [data-baseweb="tab-highlight"] {{ background-color: {BLUE}; }}

.v-fresh {{ font-size: 12px; color: {INK_SOFT}; margin: -6px 0 12px 0; }}

.v-brand {{ display:flex; align-items:center; gap:8px; }}
.v-brand b {{ font-size:22px; letter-spacing:-0.4px; color:{INK}; }}
.v-sub {{ color:{INK_SOFT}; font-size:13px; margin-top:2px; }}
.v-title {{ display:flex; align-items:center; gap:12px; margin:0 0 12px 0; }}
.v-title h1 {{ font-size:22px; font-weight:600; margin:0; padding:0; letter-spacing:-0.3px; }}
.v-date {{ padding:3px 12px; border-radius:999px; border:1px solid {LINE}; background:{CARD}; color:{INK_SOFT}; font-size:12px; }}

.v-banner {{ display:flex; gap:12px; align-items:center; padding:12px 16px; border-radius:8px; font-size:14px; margin-bottom:14px; border:1px solid; }}
.v-banner.warn {{ background:#ffeedb; border-color:#ffddb0; color:#442c00; }}
.v-banner.bad {{ background:#ffedea; border-color:#ffc9c2; color:#410002; }}
.v-banner.ok {{ background:#e6fff4; border-color:#b7eadb; color:#002018; }}
.v-banner.neutral {{ background:{CARD}; border-color:{LINE}; color:{INK}; }}

.v-kpi {{ background:{CARD}; border:1px solid {LINE}; border-radius:8px; padding:12px; height:112px;
          display:flex; flex-direction:column; justify-content:space-between; }}
.v-kpi .lab {{ font-size:12px; font-weight:500; color:{INK_SOFT}; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.v-kpi .row {{ display:flex; align-items:flex-end; justify-content:space-between; gap:4px; }}
.v-kpi .val {{ font-size:26px; font-weight:600; letter-spacing:-0.5px; color:{INK}; font-variant-numeric:tabular-nums; line-height:32px; white-space:nowrap; }}
.v-kpi .sec {{ font-size:12px; color:{INK_SOFT}; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.v-kpi.warn {{ background:#ffeedb; border-color:#ffddb0; }}
.v-kpi.warn .lab, .v-kpi.warn .val, .v-kpi.warn .sec {{ color:#442c00; }}
.v-kpi.bad {{ background:#ffedea; border-color:#ffc9c2; }}
.v-kpi.bad .lab, .v-kpi.bad .val, .v-kpi.bad .sec {{ color:#410002; }}

.v-table {{ width:100%; border-collapse:collapse; font-size:13px; }}
.v-table th {{ text-align:left; font-weight:500; color:{INK_SOFT}; font-size:12px; padding:8px 12px 8px 0; border-bottom:1px solid {LINE}; }}
.v-table td {{ padding:9px 12px 9px 0; border-bottom:1px solid {LINE}; color:{INK}; font-variant-numeric:tabular-nums; }}
.v-table .num {{ text-align:right; }}
.v-table tr:last-child td {{ border-bottom:none; }}
.neg {{ color:{BAD} !important; font-weight:500; }}
.pos {{ color:{GOOD} !important; font-weight:500; }}
.muted {{ color:{INK_SOFT} !important; }}
.v-pill {{ display:inline-block; padding:1px 8px; border-radius:999px; font-size:12px; font-weight:500; }}
.v-pill.ok {{ background:#e6fff4; color:{GOOD}; border:1px solid #b7eadb; }}
.v-pill.ko {{ background:#ffedea; color:{BAD}; border:1px solid #ffc9c2; }}
.v-note {{ font-size:13px; color:{INK_SOFT}; line-height:1.55; }}
.v-foot {{ border-top:1px solid {LINE}; margin-top:18px; padding-top:10px; font-size:12px; color:{INK_SOFT}; }}
</style>
"""


def esc(text) -> str:
    return html.escape(str(text))


def sparkline(values, color: str, width: int = 44, height: int = 22) -> str:
    """Mini-courbe SVG (tendance des 60 dernières séances) pour les cartes KPI."""
    v = np.asarray([x for x in values if np.isfinite(x)], dtype=float)
    if len(v) < 2:
        return ""
    ys = (height - 3) - (v - v.min()) / (np.ptp(v) + 1e-12) * (height - 6)
    xs = np.linspace(2, width - 2, len(v))
    points = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    return (f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" aria-hidden="true">'
            f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="1.5" '
            f'stroke-linecap="round" stroke-linejoin="round"/></svg>')


def kpi_card(label: str, value: str, secondary: str, spark: str = "", tone: str = "", secondary_class: str = "") -> str:
    """Carte indicateur : libellé, valeur, ligne secondaire, mini-courbe. tone = "", "warn" ou "bad"."""
    return (f'<div class="v-kpi {tone}"><div class="lab">{esc(label)}</div>'
            f'<div class="row"><span class="val">{esc(value)}</span>{spark}</div>'
            f'<div class="sec {secondary_class}">{esc(secondary)}</div></div>')


def banner(text: str, tone: str) -> str:
    """Bandeau de verdict. tone = "warn", "bad", "ok" ou "neutral"."""
    return f'<div class="v-banner {tone}" role="region" aria-label="Verdict">{esc(text)}</div>'


def pill(ok: bool, yes: str = "non rejeté", no: str = "rejeté") -> str:
    return f'<span class="v-pill {"ok" if ok else "ko"}">{yes if ok else no}</span>'


@dataclass
class Cell:
    """Cellule de tableau : texte échappé par défaut ; html=True pour insérer un composant (pastille)."""
    text: str
    css: str = ""
    html: bool = False


def table(headers: list[tuple[str, bool]], rows: list[list[Cell]]) -> str:
    """Tableau HTML. headers = [(titre, numérique ?)] ; les colonnes numériques sont alignées à droite."""
    head = "".join(f'<th class="{"num" if numeric else ""}">{esc(title)}</th>' for title, numeric in headers)
    body = ""
    for row in rows:
        cells = ""
        for (_, numeric), c in zip(headers, row):
            classes = " ".join(x for x in ("num" if numeric else "", c.css) if x)
            cells += f'<td class="{classes}">{c.text if c.html else esc(c.text)}</td>'
        body += f"<tr>{cells}</tr>"
    return f'<table class="v-table"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def note(text_html: str, top_margin: bool = False) -> str:
    """Paragraphe explicatif (le texte est rédigé dans le code, il peut contenir du gras)."""
    style = ' style="margin-top:10px"' if top_margin else ""
    return f'<div class="v-note"{style}>{text_html}</div>'



def chart(key: tuple, build) -> None:
    """Affiche un graphique Plotly en pleine largeur ; la figure est construite une fois par clé (voir charts.cached)."""
    st.plotly_chart(charts.cached(key, build), config=charts.PLOTLY_CONFIG, width="stretch")

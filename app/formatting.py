"""Mise en forme à la française : nombres, pourcentages, dates, ordinaux."""
from __future__ import annotations

import pandas as pd

NBSP = " "   # espace fine insécable, avant % et dans les milliers
MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def num(x: float, decimals: int = 1) -> str:
    """1234.5 -> « 1 234,5 »."""
    s = f"{x:,.{decimals}f}".replace(",", "\u0000").replace(".", ",").replace("\u0000", NBSP)
    return s.replace("-", "−")                       # vrai signe moins typographique


def signed(x: float, decimals: int = 1) -> str:
    """1.3 -> « +1,3 » ; -0.4 -> « −0,4 »."""
    return ("+" if x > 0 else "") + num(x, decimals)


def pct(x: float, decimals: int = 1, signed: bool = False) -> str:
    """0.786 -> « 78,6 % » ; signed=True -> « +78,6 % »."""
    s = num(x * 100, decimals)
    if signed and x > 0:
        s = "+" + s
    return s + NBSP + "%"


def date(ts) -> str:
    """Timestamp -> « 25 nov. 2026 »."""
    ts = pd.Timestamp(ts)
    return f"{ts.day} {MONTHS[ts.month - 1]} {ts.year}"


def ordinal(n: int) -> str:
    """95 -> « 95ᵉ », 1 -> « 1ᵉʳ »."""
    return f"{n}ᵉʳ" if n == 1 else f"{n}ᵉ"

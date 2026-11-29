"""Calendrier de cotation Xetra (approximation à base de règles).

Xetra est fermé le week-end et les jours suivants : 1er janvier, Vendredi saint, lundi de Pâques,
fête du Travail (1er mai), 24, 25 et 26 décembre, et 31 décembre.
Jusqu'en 2021, Xetra fermait aussi le lundi de Pentecôte et le jour de l'Unité allemande (3 octobre),
ainsi que le 31 octobre 2017 (jour de la Réforme, férié exceptionnel). Le calendrier Xetra 2022
indique une cotation tous les jours ouvrés sauf les 15 avril, 18 avril et 26 décembre. La règle
d'avant 2022 est déduite des données (toutes les séries du DAX sautent ces jours jusqu'en 2021) et
du calendrier 2022 ; elle reste à confirmer avec les calendriers historiques de Deutsche Börse.

Ce module ne code que ces règles récurrentes. Les fermetures exceptionnelles ou jours fériés
supplémentaires n'y sont PAS connus : l'audit signale tout désaccord entre ce calendrier et les
données au lieu de faire aveuglément confiance à l'un ou à l'autre.
"""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd


def easter_sunday(year: int) -> date:
    """Dimanche de Pâques grégorien (algorithme anonyme grégorien / Meeus-Jones-Butcher)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    weekday_shift = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * weekday_shift) // 451
    month = (h + weekday_shift - 7 * m + 114) // 31
    day = (h + weekday_shift - 7 * m + 114) % 31 + 1
    return date(year, month, day)


def xetra_holidays(year: int) -> dict[date, str]:
    easter = easter_sunday(year)
    extra = {}
    if year <= 2021:
        extra[easter + timedelta(days=50)] = "Whit Monday (closed until 2021)"
        extra[date(year, 10, 3)] = "German Unity Day (closed until 2021)"
    if year == 2017:
        extra[date(2017, 10, 31)] = "Reformation Day 2017 (one-off)"
    return extra | {
        date(year, 1, 1): "New Year's Day",
        easter - timedelta(days=2): "Good Friday",
        easter + timedelta(days=1): "Easter Monday",
        date(year, 5, 1): "Labour Day",
        date(year, 12, 24): "Christmas Eve",
        date(year, 12, 25): "Christmas Day",
        date(year, 12, 26): "Boxing Day",
        date(year, 12, 31): "New Year's Eve",
    }


def expected_sessions(start: date, end: date) -> pd.DatetimeIndex:
    """Jours ouvrés entre start et end (inclus) qui ne sont pas fériés sur Xetra."""
    days = pd.bdate_range(start, end)
    hol = set()
    for y in range(start.year, end.year + 1):
        hol |= set(xetra_holidays(y))
    return pd.DatetimeIndex([d for d in days if d.date() not in hol])


def holiday_name(d: date) -> str | None:
    return xetra_holidays(d.year).get(d)

"""Handelstag im wikifolio zu einem Bot-Signal (gemeinsam fuer execwatch.py und cashwatch.py).

Entschieden wird nach dem US-Kalender (NYSE): gehandelt wird regulaer am naechsten US-Handelstag nach dem Signal-
Schluss. Ist an dem Tag in Deutschland kein Handel (Xetra-Kalender, z. B. 24.12., 31.12., Ostermontag, 1. Mai),
verschiebt sich der Handel im wikifolio auf den naechsten Xetra-Tag. Die Sperrtage zaehlen weiter nach US-Handelstagen.
Ohne pandas_market_calendars: Wochentage (ohne Feiertage) als Rueckfallebene."""
import datetime as dt
from functools import lru_cache


@lru_cache(maxsize=None)
def _sessions(cal, start, end):
    try:
        import pandas_market_calendars as mcal
        return tuple(d.date() for d in mcal.get_calendar(cal).schedule(start_date=start, end_date=end).index)
    except Exception:
        return None


def _next(cal, d, incl):
    """Erste Sitzung von cal ab d (incl) bzw. nach d."""
    s = _sessions(cal, d - dt.timedelta(days=1), d + dt.timedelta(days=20))
    if s is None:
        x = d if incl else d + dt.timedelta(days=1)
        while x.weekday() >= 5:
            x += dt.timedelta(days=1)
        return x
    return next(x for x in s if (x >= d if incl else x > d))


def wf_trade_day(signal=None, trade=None):
    """signal: Schluss, auf den der Bot entschieden hat; trade: vom Bot gemeldeter (US-)Handelstag, falls vorhanden.
    -> Tag, an dem im wikifolio tatsaechlich gehandelt werden kann."""
    if trade is None:
        if signal is None:
            return None
        trade = _next("XNYS", signal, incl=False)
    return _next("XETR", trade, incl=True)

"""Selbsttest: liefern beide Yahoo-Bibliotheken (yfinance, yahooquery) dieselben Kurse für alle Signal- und Produktwerte?

Bots und Dashboard laden über dashboard-data/yahoo_compat.py (zuerst yfinance, Rückfall yahooquery). Weichen die beiden
für einen Ticker ab (andere Handelstage oder Kurse > 1e-5, ganze Historie, mit Ausschüttungen bereinigt), stimmt bei
einer der beiden etwas nicht – dann rot. Liefert eine Bibliothek gar nichts oder ist es ein bekannter Fehler
(yahoo_compat.KNOWN, z. B. ^BSESN in yahooquery 2.x), nur ein Hinweis.
Aufruf: python3 tests/yahoo_libs.py   (Exit-Code 1 bei Abweichung)"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dashboard-data"))
import yahoo_compat as YC  # noqa: E402

T = ["QQQ", "^NDX", "INDA", "^BSESN", "EEM", "EEMS", "AW1T.DE", "BTC-USD", "GC=F", "GLD", "^SP500TR", "TIP", "TLT", "IEF",
     "DBC", "BIL", "EXW1.DE", "USO", "CL=F", "^STOXX50E", "EURUSD=X", "3USL.L", "IUSQ.DE", "XEON.DE"]
print("Versionen:", YC.versions())
res = YC.compare(T, period="max")
bad = [t for t, r in res.items() if r["ok"] is False]
for t, r in res.items():
    print(f"{'OK    ' if r['ok'] else 'FEHLER' if r['ok'] is False else 'HINWEIS'} {t:10s} {r['detail']}")
summ = os.environ.get("GITHUB_STEP_SUMMARY")
if summ:
    with open(summ, "a", encoding="utf-8") as f:
        f.write("### Yahoo-Bibliotheken\n" + "\n".join(
            f"- {'✅' if r['ok'] else '❌' if r['ok'] is False else '⚠️'} {t}: {r['detail']}" for t, r in res.items()) + "\n")
sys.exit(1 if bad else 0)

"""Offline-Tests der Dashboard-Logik (ohne Netz): python3 -m unittest discover -s tests -v

Geprüft werden die Teile, die bei einem Fehler still falsche Hinweise oder falsche Anzeigen erzeugen würden:
Kursabgleich (pricecheck.py), Pushes wikifolio vs. Bot-Soll und Monatsvorschau (notify.py), Token-Warnung und
Einmal-Hinweise (refresh.py), Token-Prüfung (kick_bots.py)."""
import csv
import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from unittest import mock
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "dashboard-data"))
sys.argv = sys.argv[:1]                      # refresh.py liest sys.argv[1] als Arbeitsordner

import pricecheck as PC                      # noqa: E402
import notify as N                           # noqa: E402
import refresh as R                          # noqa: E402
import kick_bots as K                        # noqa: E402
import execwatch as X                        # noqa: E402

TZ = ZoneInfo("Europe/Berlin")


def days(start, n):
    """n Werktage ab start"""
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += dt.timedelta(days=1)
    return out


class PriceCheck(unittest.TestCase):
    LAST = dt.date(2026, 12, 4)              # Freitag
    TODAY = dt.date(2026, 12, 6)
    FRED = {sym: t for t, (_, _, _, src, sym, _) in PC.SIGNALS.items() if src == "fred"}

    def run_check(self, yahoo, other, coin=None, used="yfinance", lib_name="yahooquery2"):
        """other(t) -> zweite Quelle für den Yahoo-Ticker t (FRED bzw. zweite Bibliothek); OSError = nicht erreichbar"""
        lib_t = [t for t, v in PC.SIGNALS.items() if v[3] == "lib"]
        lib = {}
        for t in lib_t:
            try:
                lib[t] = other(t)
            except OSError:
                pass
        with mock.patch.object(PC, "yahoo", return_value=(yahoo, {t: used for t in PC.SIGNALS})), \
                mock.patch.object(PC, "other_lib", return_value=(lib, {t: lib_name for t in lib})), \
                mock.patch.object(PC, "fred", side_effect=lambda s, st: other(self.FRED[s])), \
                mock.patch.object(PC, "coinbase", side_effect=lambda p, st: coin if coin is not None else other(p)):
            rows = PC.check(self.LAST, self.TODAY)
        return {r["ticker"]: r for r in rows}

    def base(self):
        d = days(dt.date(2026, 11, 6), 21)
        self.assertEqual(d[-1], self.LAST)
        px = {t: {x: 100 + i for i, x in enumerate(d)} for t in PC.SIGNALS}
        btc = {self.LAST + dt.timedelta(days=k): 90000.0 + k for k in range(-25, 2)}   # inkl. Sa 05.12. (und So 06.12. = heute)
        px["BTC-USD"] = btc
        oth = {t: {x: 100 + i for i, x in enumerate(d)} for t in PC.SIGNALS if t != "BTC-USD"}
        return d, px, oth, btc

    def test_all_equal(self):
        d, px, oth, btc = self.base()
        rows = self.run_check(px, lambda t: oth[t], coin=dict(btc))
        self.assertEqual(rows["TLT"]["status"], "ok")
        self.assertEqual(rows["TLT"]["date"], self.LAST.isoformat())
        self.assertEqual(rows["TLT"]["days"], PC.WINDOW)
        self.assertIn("zweite Bibliothek", rows["TLT"]["source"])
        self.assertEqual(rows["^NDX"]["source"], "FRED (NASDAQ100)")
        self.assertEqual(rows["^SP500TR"]["status"], "ok")      # Tagesrendite gleich
        self.assertEqual(rows["BTC-USD"]["status"], "ok")
        self.assertEqual(rows["BTC-USD"]["date"], "2026-12-05")  # UTC-Tagesschluss Samstag, nicht der laufende Sonntag
        self.assertEqual(rows["^BSESN"]["status"], "na")        # yahooquery 2.x: bekannter Datumsfehler -> ausgesetzt
        self.assertFalse(rows["^BSESN"]["stale"])
        st, txt = PC.summary(list(rows.values()))
        self.assertEqual(st, "ok")
        self.assertTrue(txt.startswith("15 Werte gleich"), txt)

    def test_bsesn_compared_without_yahooquery2(self):
        d, px, oth, btc = self.base()
        rows = self.run_check(px, lambda t: oth[t], coin=dict(btc), lib_name="yahooquery3")
        self.assertEqual(rows["^BSESN"]["status"], "ok")

    def test_deviation_and_alert_window(self):
        d, px, oth, btc = self.base()
        px["TLT"] = dict(px["TLT"]); px["TLT"][d[-2]] *= 1.01            # 1 % daneben am vorletzten Tag
        px["QQQ"] = dict(px["QQQ"]); px["QQQ"][d[-8]] *= 0.99            # alter Fehler: angezeigt, aber kein Push mehr
        rows = self.run_check(px, lambda t: oth[t], coin=dict(btc))
        t = rows["TLT"]
        self.assertEqual(t["status"], "warn")
        self.assertEqual([b["date"] for b in t["recent_bad"]], [d[-2].isoformat()])
        self.assertAlmostEqual(t["maxdev"], 0.01, places=5)
        q = rows["QQQ"]
        self.assertEqual(q["status"], "warn")
        self.assertEqual(q["recent_bad"], [])
        self.assertEqual(len(q["bad"]), 1)
        st, txt = PC.summary(list(rows.values()))
        self.assertEqual(st, "warn")
        self.assertIn("US-Treasury 20y+: Yahoo weicht +1.00 %", txt)

    def test_within_tolerance(self):
        d, px, oth, btc = self.base()
        px["TLT"] = dict(px["TLT"]); px["TLT"][d[-1]] *= 1.00005         # 0,005 % < 0,01 %
        px["^NDX"] = dict(px["^NDX"]); px["^NDX"][d[-1]] *= 1.0008       # 0,08 % < 0,1 % (FRED)
        rows = self.run_check(px, lambda t: oth[t], coin=dict(btc))
        self.assertEqual(rows["TLT"]["status"], "ok")
        self.assertEqual(rows["^NDX"]["status"], "ok")

    def test_missing_day_but_not_newest(self):
        d, px, oth, btc = self.base()
        px["EEM"] = {k: v for k, v in px["EEM"].items() if k != d[-3]}
        px["IEF"] = {k: v for k, v in px["IEF"].items() if k != d[-1]}    # jüngster Tag fehlt: kommt bei Yahoo oft später
        rows = self.run_check(px, lambda t: oth[t], coin=dict(btc))
        self.assertEqual(rows["EEM"]["missing"], [d[-3].isoformat()])
        self.assertEqual(rows["EEM"]["status"], "warn")
        self.assertEqual(rows["IEF"]["missing"], [])
        self.assertEqual(rows["IEF"]["status"], "ok")

    def test_return_check_sp500tr(self):
        d, px, oth, btc = self.base()
        # S&P 500 TR gegen FRED SP500: Tagesrendite +0,5 % daneben (Toleranz 0,1 %) -> Warnung; Kursniveau egal
        g = {x: 5000.0 + i for i, x in enumerate(d)}
        g[d[-1]] = g[d[-2]] * 1.005 + 1
        px["^SP500TR"] = g
        rows = self.run_check(px, lambda t: oth[t], coin=dict(btc))
        self.assertEqual(rows["^SP500TR"]["status"], "warn")
        self.assertEqual(rows["^SP500TR"]["kind"], "ret")

    def test_unreachable_and_stale(self):
        d, px, oth, btc = self.base()
        px["^BSESN"] = {k: v for k, v in px["^BSESN"].items() if k <= d[-6]}

        def other(t):
            if t in ("TIP", "^NDX"):
                raise OSError("down")
            return oth[t]
        rows = self.run_check(px, other, coin=dict(btc))
        self.assertEqual(rows["TIP"]["status"], "unreachable")
        self.assertEqual(rows["^NDX"]["status"], "unreachable")
        self.assertTrue(rows["^BSESN"]["stale"])
        st, txt = PC.summary(list(rows.values()))
        self.assertEqual(st, "warn")
        self.assertIn("Sensex Indien: Yahoo-Kurs veraltet", txt)
        self.assertIn("zweite Quelle nicht erreichbar für 2 von 15 Werten", txt)


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f)


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


class Tracking(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def setup_data(self, wf):
        # Bot-Soll nach Gebühren als Index (100 = Start); wikifolio als Rendite seit Start
        write_json(os.path.join(self.d, "tracking.json"), [{"key": "levgtaa", "date": "2026-12-03", "bot": 121.0, "bot_net": 120.0},
                                                           {"key": "levgtaa", "date": "2026-12-04", "bot": 121.0, "bot_net": 120.0}])
        write_csv(os.path.join(self.d, "wikifolio_history.csv"),
                  [{"key": "levgtaa", "date": d, "perf_since_start": v} for d, v in wf])

    def test_levels(self):
        st = {}
        self.setup_data([("2026-12-03", 0.20), ("2026-12-04", 0.20)])
        self.assertEqual(N.tracking_alerts(self.d, st), [])
        self.assertEqual(st["trk_levgtaa"], 0)
        # beide Tage 1,12/1,20 - 1 = -6,7 % -> Stufe 2 (über 6 %)
        self.setup_data([("2026-12-03", 0.12), ("2026-12-04", 0.12)])
        out = N.tracking_alerts(self.d, st)
        self.assertEqual(len(out), 1)
        self.assertIn("-6,7 %", out[0][1])
        self.assertIn("über 6 %", out[0][1])
        self.assertEqual(st["trk_levgtaa"], 2)
        self.assertEqual(N.tracking_alerts(self.d, st), [])              # gleiche Stufe: nicht noch einmal
        # nur ein Tag abweichend -> kleinere Stufe zählt, kein Hinweis, Stufe zurückgesetzt
        self.setup_data([("2026-12-03", 0.20), ("2026-12-04", 0.12)])
        self.assertEqual(N.tracking_alerts(self.d, st), [])
        self.assertEqual(st["trk_levgtaa"], 0)

    def test_text_uses_same_day_bot(self):
        # wikifolio-Stand vom 04.12. (Abruf danach gesperrt), Bot-Soll läuft bis 08.12. weiter:
        # Meldung nennt das Bot-Soll vom 04.12. (+20,0 %), nicht das neueste (+30,0 %)
        st = {}
        self.setup_data([("2026-12-03", 0.12), ("2026-12-04", 0.12)])
        write_json(os.path.join(self.d, "tracking.json"), [{"key": "levgtaa", "date": "2026-12-03", "bot": 121.0, "bot_net": 120.0},
                                                           {"key": "levgtaa", "date": "2026-12-04", "bot": 121.0, "bot_net": 120.0},
                                                           {"key": "levgtaa", "date": "2026-12-08", "bot": 131.0, "bot_net": 130.0}])
        out = N.tracking_alerts(self.d, st)
        self.assertEqual(len(out), 1)
        self.assertIn("+20,0 %", out[0][1])
        self.assertNotIn("+30,0 %", out[0][1])
        self.assertIn("-6,7 %", out[0][1])

    def test_sign_flip_is_no_alert(self):
        st = {}
        self.setup_data([("2026-12-03", 0.30), ("2026-12-04", 0.10)])     # +8 %, dann -8 %
        self.assertEqual(N.tracking_alerts(self.d, st), [])
        self.assertEqual(st["trk_levgtaa"], 0)


class WikifolioInterval(unittest.TestCase):
    """Schonender Abruf von wikifolio.com: tagsüber höchstens alle 2 h, einmal ab 22:15 (Tagesschluss), nachts nicht."""
    def at(self, h, m=0, day=11):
        return dt.datetime(2026, 12, day, h, m, tzinfo=TZ)

    def iso(self, h, m=0, day=11):
        return self.at(h, m, day).isoformat(timespec="minutes")

    def test_daytime_every_2h(self):
        self.assertEqual(R.wf_due(self.iso(9, 30), self.at(10, 30)), (False, self.at(11, 30)))
        self.assertTrue(R.wf_due(self.iso(9, 30), self.at(11, 30))[0])

    def test_evening_once(self):
        self.assertTrue(R.wf_due(self.iso(21, 30), self.at(22, 30))[0])          # Tagesschluss-Stand immer holen
        self.assertFalse(R.wf_due(self.iso(22, 30), self.at(23, 0))[0])         # danach Ruhe
        self.assertEqual(R.wf_due(self.iso(21, 30), self.at(22, 0)), (False, self.at(22, 15)))

    def test_night_quiet_until_7(self):
        self.assertEqual(R.wf_due(self.iso(22, 30, 10), self.at(3, 0)), (False, self.at(7, 0)))
        self.assertTrue(R.wf_due(self.iso(22, 30, 10), self.at(7, 0))[0])

    def test_no_previous_fetch(self):
        self.assertEqual(R.wf_due(None, self.at(3, 0)), (True, None))


class LangSchwarz(unittest.TestCase):
    """Rückfall für Kurs und Wertentwicklung, solange wikifolio.com sperrt (refresh.ls_overlay)."""
    PREV = {"key": "levgtaa", "created": "2026-10-01", "price": 80.0, "perf_since_start": -0.2, "high_watermark": 103.0,
            "max_loss": -0.30, "asOf": "2026-12-08", "invested": 0, "vola": 0.5}
    HIST = [{"date": "2026-11-29", "key": "levgtaa", "price": "70.0"}, {"date": "2026-12-08", "key": "levgtaa", "price": "80.0"}]

    def pts(self, *pv):
        return [(dt.date.fromisoformat(d), v, dt.datetime.fromisoformat(d + "T12:00:00+01:00")) for d, v in pv]

    def test_overlay(self):
        r = R.ls_overlay(dict(self.PREV), self.pts(("2026-12-16", 79.0), ("2026-12-30", 84.0)), self.HIST)
        self.assertEqual(r["price"], 84.0)
        self.assertAlmostEqual(r["perf_since_start"], -0.16)
        self.assertAlmostEqual(r["perf_ytd"], -0.16)                 # im Startjahr = seit Start
        self.assertAlmostEqual(r["perf_1m"], 84 / 70 - 1)            # Kurs am oder vor 30.11.
        self.assertEqual(r["high_watermark"], 103.0)
        self.assertEqual(r["max_loss"], -0.30)
        self.assertEqual(r["asOf"], "2026-12-30")
        self.assertEqual(r["ls"]["wf_asOf"], "2026-12-08")
        self.assertEqual(r["vola"], 0.5)                             # übrige Kennzahlen bleiben vom letzten Stand
        r2 = R.ls_overlay(r, self.pts(("2026-12-31", 110.0)), self.HIST)   # zweiter Lauf auf dem Ergebnis des ersten
        self.assertEqual(r2["ls"]["wf_asOf"], "2026-12-08")
        self.assertEqual(r2["high_watermark"], 110.0)
        h3 = self.HIST + [{"date": "2026-12-31", "key": "levgtaa", "price": "110.0", "src": "ls"}]
        r3 = R.ls_overlay(r2, self.pts(("2027-01-04", 99.0)), h3)
        self.assertEqual(r3["max_loss"], -0.30)                      # −10 % vom Hoch ist weniger tief als der bisherige
        self.assertAlmostEqual(r3["perf_ytd"], 99 / 110 - 1)         # Basis: letzter Kurs 2026 (auch aus L&S)
        r4 = R.ls_overlay(r3, self.pts(("2027-01-05", 70.0)), h3)
        self.assertAlmostEqual(r4["max_loss"], 70 / 110 - 1)         # neuer tiefster Rückgang

    def test_implausible(self):
        with self.assertRaises(RuntimeError):
            R.ls_overlay(dict(self.PREV), self.pts(("2026-12-16", 7.9)), self.HIST)          # Einheitenfehler
        with self.assertRaises(RuntimeError):
            R.ls_overlay(dict(self.PREV), self.pts(("2026-12-16", 80.0), ("2026-12-17", 40.0)), self.HIST)


class ManualFacts(unittest.TestCase):
    """wf_manual.json: ergänzt Status/Emission, solange der Abruf gesperrt ist; ein erfolgreicher Abruf hat Vorrang."""
    MAN = {"levgtaa": {"status": "Investierbar", "emission": "2026-12-15", "isin": None, "note": "laut Trader"}}

    def run_with(self, row):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "m.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump(self.MAN, f)
            with mock.patch.object(R, "MANUAL", p):
                return R.apply_manual(row)

    def test_fills_while_blocked_and_is_stable(self):
        old = {"key": "levgtaa", "status": "Vorschau", "isin": None, "emission": None}
        a = self.run_with(old)
        self.assertEqual((a["status"], a["emission"], a["manual"]["fields"]), ("Investierbar", "2026-12-15", ["status", "emission"]))
        self.assertEqual(self.run_with(a), a)                    # nächster Lauf mit diesem Stand: unverändert

    def test_fetched_wins(self):
        got = {"key": "levgtaa", "status": "Investierbar", "isin": "DE000TEST0001", "emission": "2026-12-14"}
        self.assertEqual(self.run_with(got), got)
        got2 = {**got, "emission": None}
        b = self.run_with(got2)
        self.assertEqual((b["emission"], b["manual"]["fields"]), ("2026-12-15", ["emission"]))

    def test_other_key_untouched(self):
        row = {"key": "levtipsregime", "status": "Vorschau"}
        self.assertEqual(self.run_with(row), row)


class Preview(unittest.TestCase):
    def test_preview_once_on_decision_day(self):
        with tempfile.TemporaryDirectory() as d:
            write_json(os.path.join(d, "strategies.json"),
                       [{"key": "levgtaa", "nextDecision": "2026-12-31"}, {"key": "mrreboundgtaa", "nextDecision": "2027-01-29"}])
            write_json(os.path.join(d, "allocations.json"),
                       [{"strategy": "levgtaa", "asset": "NASDAQ100", "weight": 0.6}, {"strategy": "levgtaa", "asset": "GOLD", "weight": 0.36}])
            write_csv(os.path.join(d, "daily_levgtaa.csv"),
                      [{"date": "2026-12-30", "NASDAQ100": 0.6, "BTC": 0.4, "UST_IEF": 0, "GOLD": 0, "cash": 0, "vt_factor": 1,
                        "platz1": "BTC", "btc_date": "2026-12-30", "btc_final": 0}])
            st = {}
            self.assertEqual(N.preview_alerts(d, st, dt.datetime(2026, 12, 30, 9, tzinfo=TZ)), [])
            out = N.preview_alerts(d, st, dt.datetime(2026, 12, 31, 9, tzinfo=TZ))
            self.assertEqual(len(out), 1)
            title, body = out[0]
            self.assertIn("levGTAA", title)
            self.assertIn("60,0 % Nasdaq · 40,0 % Bitcoin", body)
            self.assertIn("60,0 % Nasdaq · 36,0 % Gold · 4,0 % Cash (XEON)", body)
            self.assertIn("Bitcoin vorläufig", body)
            st.update({k: True for k in ("pre_levgtaa_2026-12-31",)})
            self.assertEqual(N.preview_alerts(d, st, dt.datetime(2026, 12, 31, 15, tzinfo=TZ)), [])


class Execution(unittest.TestCase):
    LOG = ["saved_at", "stand", "wikifolio", "product", "stueck", "kurs_eur", "wert_eur"]

    def setup(self, d, alloc, saves, trade="2026-12-01"):
        write_json(os.path.join(d, "allocations.json"), alloc)
        write_json(os.path.join(d, "strategies.json"), [{"key": "levgtaa", "tradeDate": trade},
                                                       {"key": "levtipsregime", "since": "2026-08-28"}])
        write_json(os.path.join(d, "wikifolios.json"), [{"key": "levgtaa", "created": "2026-10-01"}, {"key": "levtipsregime", "created": "2026-10-01"}])
        write_csv(os.path.join(d, "holdings_log.csv"), [dict(zip(self.LOG, r)) for r in saves])

    def test_levels_and_once(self):
        alloc = [{"strategy": "levgtaa", "asset": "NASDAQ100", "weight": 0.6}, {"strategy": "levgtaa", "asset": "BTC", "weight": 0.4},
                 {"strategy": "levtipsregime", "asset": "CASH", "weight": 1.0}]
        old = [("2026-11-02T12:00+01:00", "2026-11-02", "levgtaa", "MM", 500, "", 100000.0),
               ("2026-11-02T12:00+01:00", "2026-11-02", "levtipsregime", "MM", 500, "", 100000.0)]
        with tempfile.TemporaryDirectory() as d:
            self.setup(d, alloc, old)
            # Handelstag 01.12., 10 Uhr: noch Zeit -> fällig, keine Meldung
            r = {x["key"]: x for x in X.check(d, dt.datetime(2026, 12, 1, 10, tzinfo=TZ))}
            self.assertEqual(r["levgtaa"]["status"], "pending")
            self.assertAlmostEqual(r["levgtaa"]["gap"], 1.0)
            self.assertEqual(r["levtipsregime"]["status"], "ok")
            st = {}
            self.assertEqual(X.alerts(d, st, dt.datetime(2026, 12, 1, 10, tzinfo=TZ)), [])
            # ab 17:30: Erinnerung, genau einmal
            out = X.alerts(d, st, dt.datetime(2026, 12, 1, 18, tzinfo=TZ))
            self.assertEqual(len(out), 1)
            self.assertIn("LevGTAA", out[0][0])
            self.assertIn("60 % 3x Nasdaq 100 · 40 % Bitcoin", out[0][1])
            self.assertIn("Seit dem Bot-Handel vom 01.12.2026 nichts gespeichert", out[0][1])
            self.assertEqual(X.alerts(d, st, dt.datetime(2026, 12, 2, 9, tzinfo=TZ)), [])
            # umgesetzt und gespeichert (Bitcoin auf zwei Produkte verteilt, 3 % Cash-Puffer) -> ok
            self.setup(d, alloc, old + [("2026-12-01T15:00+01:00", "2026-12-01", "levgtaa", p, 1, "", v) for p, v in
                                        (("NDX3", 58000.0), ("BTC1", 20000.0), ("BTCW", 19000.0), ("CASH", 3000.0))])
            r = {x["key"]: x for x in X.check(d, dt.datetime(2026, 12, 1, 18, tzinfo=TZ))}
            self.assertEqual(r["levgtaa"]["status"], "ok")
            self.assertLess(r["levgtaa"]["gap"], 0.05)
            # nach dem Handel gespeichert, aber falsch umgesetzt -> „Order prüfen“
            self.setup(d, alloc, old + [("2026-12-01T15:00+01:00", "2026-12-01", "levgtaa", "NDX3", 1, "", 100000.0)])
            r = {x["key"]: x for x in X.check(d, dt.datetime(2026, 12, 1, 18, tzinfo=TZ))}
            self.assertEqual(r["levgtaa"]["status"], "open")
            self.assertIn("Order prüfen", r["levgtaa"]["detail"])

    def test_unknown_without_save(self):
        with tempfile.TemporaryDirectory() as d:
            self.setup(d, [{"strategy": "levgtaa", "asset": "GOLD", "weight": 1.0}], [("x", "2026-11-02", "other", "MM", 1, "", 1.0)])
            r = {x["key"]: x for x in X.check(d, dt.datetime(2026, 12, 3, 18, tzinfo=TZ))}
            self.assertEqual(r["levgtaa"]["status"], "unknown")
            self.assertEqual(X.alerts(d, {}, dt.datetime(2026, 12, 3, 18, tzinfo=TZ)), [])


class Signal(unittest.TestCase):
    def test_xeon_switch_is_same_key(self):
        a = N._signal("1xgtaa", {"date": "x", "GOLD": "0.4", "CASH_USD": "0.6", "cash": "0"})
        b = N._signal("1xgtaa", {"date": "x", "GOLD": "0.4", "CASH_USD": "0", "cash": "0.6"})
        self.assertEqual(a[0], b[0])


class RefreshHelpers(unittest.TestCase):
    def test_token_problem(self):
        now = dt.datetime(2026, 12, 6, 12, tzinfo=TZ)
        with mock.patch.object(R, "NOW", now), mock.patch.dict(R.TOKEN, {}, clear=True):
            self.assertEqual(R.token_problem(), (None, None))
            R.TOKEN.update(status="invalid")
            self.assertEqual(R.token_problem()[0], "token_invalid")
            R.TOKEN.update(status="ok", expires="2027-03-01T00:00+00:00")
            self.assertEqual(R.token_problem(), (None, None))
            R.TOKEN.update(expires="2026-12-15T10:00+00:00")
            k, txt = R.token_problem()
            self.assertEqual(k, "token_exp_2026-12-15")
            self.assertIn("15.12.2026", txt)

    def test_once(self):
        seen, calls = set(), []

        def fake(title, body, tags=None):
            calls.append(title)
            return True
        with mock.patch.dict(os.environ, {}, clear=False), mock.patch("send_ntfy.send_ntfy", side_effect=fake):
            with mock.patch.object(R, "NOW", dt.datetime(2026, 12, 6, 23, tzinfo=TZ)):
                self.assertIsNone(R.once(seen, "k1", "T", "B"))            # Nachtruhe: nicht senden, nicht merken
            self.assertEqual(seen, set())
            with mock.patch.object(R, "NOW", dt.datetime(2026, 12, 6, 8, tzinfo=TZ)):
                self.assertEqual(R.once(seen, "k1", "T", "B"), ("T", True))
                self.assertIsNone(R.once(seen, "k1", "T", "B"))            # nur einmal
        self.assertEqual(calls, ["T"])
        self.assertEqual(seen, {"k1"})
        with mock.patch("send_ntfy.send_ntfy", return_value=None), \
                mock.patch.object(R, "NOW", dt.datetime(2026, 12, 6, 8, tzinfo=TZ)):
            self.assertIsNone(R.once(seen, "k2", "T", "B"))                # kein Topic: nichts gemerkt
        self.assertNotIn("k2", seen)
        with mock.patch("send_ntfy.send_ntfy", return_value=False), \
                mock.patch.object(R, "NOW", dt.datetime(2026, 12, 6, 8, tzinfo=TZ)):
            self.assertEqual(R.once(seen, "k3", "T", "B"), ("T", False))   # Fehlschlag: nächster Lauf versucht es wieder
        self.assertNotIn("k3", seen)


class KickToken(unittest.TestCase):
    class Resp:
        def __init__(self, exp):
            self.headers = {"github-authentication-token-expiration": exp} if exp else {}

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def test_token_check(self):
        import urllib.error
        self.assertEqual(K.token_check("")["status"], "missing")
        with mock.patch("urllib.request.urlopen", return_value=self.Resp("2027-01-05 10:00:00 UTC")):
            r = K.token_check("x")
        self.assertEqual((r["status"], r["expires"]), ("ok", "2027-01-05T10:00+00:00"))
        with mock.patch("urllib.request.urlopen", return_value=self.Resp("2027-01-05 10:00:00 +0100")):
            self.assertEqual(K.token_check("x")["expires"], "2027-01-05T10:00+01:00")
        with mock.patch("urllib.request.urlopen", return_value=self.Resp(None)):
            self.assertEqual(K.token_check("x")["expires"], None)              # Token ohne Ablaufdatum
        err = urllib.error.HTTPError("u", 401, "Unauthorized", {}, None)
        with mock.patch("urllib.request.urlopen", side_effect=err):
            self.assertEqual(K.token_check("x")["status"], "invalid")


if __name__ == "__main__":
    unittest.main()


def test_wf_trade_day_xetra():
    import tradecal as T
    d = dt.date
    assert T.wf_trade_day(d(2026, 12, 30)) == d(2027, 1, 4)      # US 31.12. offen, Xetra zu -> 04.01.
    assert T.wf_trade_day(d(2027, 1, 15)) == d(2027, 1, 19)      # US-Feiertag 18.01. (MLK) -> 19.01.
    assert T.wf_trade_day(d(2026, 4, 2)) == d(2026, 4, 7)        # Karfreitag zu, Ostermontag Xetra zu
    assert T.wf_trade_day(None, d(2026, 5, 1)) == d(2026, 5, 4)  # Bot-Handelstag 1. Mai -> naechster Xetra-Tag
    assert T.wf_trade_day(d(2026, 12, 22)) == d(2026, 12, 23)


def test_kick_trade_day_xetra():
    """Bot-Anstoss am Handelstag im wikifolio: US-Handelstag 01.05. (Xetra zu) -> erst am 04.05."""
    utc = dt.timezone.utc
    st = {"updated": "2026-04-30T23:05:00+00:00", "asOf": "2026-04-30", "tradeDate": "2026-05-01"}
    ok, why = K.decide(st, dt.datetime(2026, 5, 1, 9, 0, tzinfo=utc), exp=dt.date(2026, 4, 30),
                       last_run=dt.datetime(2026, 4, 30, 23, 0, tzinfo=utc))
    assert not ok, why
    st["asOf"] = "2026-05-01"
    ok, why = K.decide(st, dt.datetime(2026, 5, 4, 9, 0, tzinfo=utc), exp=dt.date(2026, 5, 1),
                       last_run=dt.datetime(2026, 5, 2, 23, 0, tzinfo=utc))
    assert ok and "Handelstag 04.05." in why, why


def test_equity_trade_on_xetra_day():
    """Performance-Kurven: Signal 30.12.2026, US-Handelstag 31.12. (Xetra zu) -> Umschichtung erst am 04.01.2027."""
    import pandas as pd
    import equity as EQ
    grid = pd.DatetimeIndex(pd.to_datetime(["2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31", "2027-01-04", "2027-01-05"]))
    flat = pd.Series(100.0, index=grid)
    prices = {"SPX3": flat, "BTC1": flat, "UST3": pd.Series([100, 100, 100, 100, 120, 120], index=grid, dtype=float)}
    dec = pd.DataFrame({"date": ["2026-12-14", "2026-12-30"], "state": ["IEF", "CASH"], "rebalance": ["daily", "daily"]})
    old = EQ.XETRA_OPEN
    try:
        EQ.XETRA_OPEN = None                                         # nur US-Kalender: verkauft am 31.12. (100)
        us = EQ.simulate("levtips", dec, prices, grid, cash_in=None)
        EQ.XETRA_OPEN = set(grid) - {pd.Timestamp("2026-12-31")}      # Xetra zu am 31.12.: verkauft am 04.01. (120)
        de = EQ.simulate("levtips", dec, prices, grid, cash_in=None)
    finally:
        EQ.XETRA_OPEN = old
    assert abs(us.iloc[-1] / us.iloc[0] - 1.0) < 0.01, us.tolist()
    assert abs(de.iloc[-1] / de.iloc[0] - 1.2) < 0.01, de.tolist()

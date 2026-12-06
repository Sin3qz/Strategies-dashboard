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

    def run_check(self, yahoo, other, coin=None):
        series = {}
        with mock.patch.object(PC, "yahoo", return_value=yahoo), \
                mock.patch.object(PC, "nasdaq", side_effect=lambda s, c, st: other(s)), \
                mock.patch.object(PC, "coinbase", side_effect=lambda p, st: coin if coin is not None else other(p)):
            rows = PC.check(self.LAST, self.TODAY)
        return {r["ticker"]: r for r in rows}

    def base(self):
        d = days(dt.date(2026, 11, 6), 21)
        self.assertEqual(d[-1], self.LAST)
        px = {t: {x: 100 + i for i, x in enumerate(d)} for t in PC.SIGNALS}
        btc = {self.LAST + dt.timedelta(days=k): 90000.0 + k for k in range(-25, 2)}   # inkl. Sa 05.12. (und So 06.12. = heute)
        px["BTC-USD"] = btc
        nas = {s[0]: {x: 100 + i for i, x in enumerate(d)} for _, _, _, src, s, _ in PC.SIGNALS.values() if src == "nasdaq"}
        return d, px, nas, btc

    def test_all_equal(self):
        d, px, nas, btc = self.base()
        rows = self.run_check(px, lambda s: nas[s], coin=dict(btc))
        self.assertEqual(rows["TLT"]["status"], "ok")
        self.assertEqual(rows["TLT"]["date"], self.LAST.isoformat())
        self.assertEqual(rows["TLT"]["days"], PC.WINDOW)
        self.assertEqual(rows["^SP500TR"]["status"], "ok")      # Tagesrendite gleich
        self.assertEqual(rows["BTC-USD"]["status"], "ok")
        self.assertEqual(rows["BTC-USD"]["date"], "2026-12-05")  # UTC-Tagesschluss Samstag, nicht der laufende Sonntag
        self.assertEqual(rows["^BSESN"]["status"], "na")
        self.assertFalse(rows["^BSESN"]["stale"])
        st, txt = PC.summary(list(rows.values()))
        self.assertEqual(st, "ok")
        self.assertTrue(txt.startswith("13 Werte gleich"), txt)

    def test_deviation_and_alert_window(self):
        d, px, nas, btc = self.base()
        px["TLT"] = dict(px["TLT"]); px["TLT"][d[-2]] *= 1.01            # 1 % daneben am vorletzten Tag
        px["QQQ"] = dict(px["QQQ"]); px["QQQ"][d[-8]] *= 0.99            # alter Fehler: angezeigt, aber kein Push mehr
        rows = self.run_check(px, lambda s: nas[s], coin=dict(btc))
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
        d, px, nas, btc = self.base()
        px["TLT"] = dict(px["TLT"]); px["TLT"][d[-1]] *= 1.004           # 0,4 % < 0,5 %
        rows = self.run_check(px, lambda s: nas[s], coin=dict(btc))
        self.assertEqual(rows["TLT"]["status"], "ok")

    def test_missing_day_but_not_newest(self):
        d, px, nas, btc = self.base()
        px["EEM"] = {k: v for k, v in px["EEM"].items() if k != d[-3]}
        px["IEF"] = {k: v for k, v in px["IEF"].items() if k != d[-1]}    # jüngster Tag fehlt: kommt bei Yahoo oft später
        rows = self.run_check(px, lambda s: nas[s], coin=dict(btc))
        self.assertEqual(rows["EEM"]["missing"], [d[-3].isoformat()])
        self.assertEqual(rows["EEM"]["status"], "warn")
        self.assertEqual(rows["IEF"]["missing"], [])
        self.assertEqual(rows["IEF"]["status"], "ok")

    def test_return_proxy(self):
        d, px, nas, btc = self.base()
        # Gold-Future: Tagesrendite +5 % gegen GLD (Toleranz 4 %) -> Warnung; Kursniveau spielt keine Rolle
        g = {x: 2000.0 + i for i, x in enumerate(d)}
        g[d[-1]] = g[d[-2]] * 1.05 + 1
        px["GC=F"] = g
        rows = self.run_check(px, lambda s: nas[s], coin=dict(btc))
        self.assertEqual(rows["GC=F"]["status"], "warn")
        self.assertEqual(rows["GC=F"]["kind"], "ret")

    def test_unreachable_and_stale(self):
        d, px, nas, btc = self.base()
        px["^BSESN"] = {k: v for k, v in px["^BSESN"].items() if k <= d[-6]}

        def other(s):
            if s == "TIP":
                raise OSError("down")
            return nas[s]
        rows = self.run_check(px, other, coin=dict(btc))
        self.assertEqual(rows["TIP"]["status"], "unreachable")
        self.assertTrue(rows["^BSESN"]["stale"])
        st, txt = PC.summary(list(rows.values()))
        self.assertEqual(st, "warn")
        self.assertIn("Sensex (India): Yahoo-Kurs veraltet", txt)
        self.assertIn("zweite Quelle nicht erreichbar für 1 von 13 Werten", txt)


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

    def test_sign_flip_is_no_alert(self):
        st = {}
        self.setup_data([("2026-12-03", 0.30), ("2026-12-04", 0.10)])     # +8 %, dann -8 %
        self.assertEqual(N.tracking_alerts(self.d, st), [])
        self.assertEqual(st["trk_levgtaa"], 0)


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

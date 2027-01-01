"""Push-Hinweise (ntfy) des Dashboards — zusaetzlich zu den Handels-Pushes der Bots.

Meldet je einmal, wenn
  - das simulierte Tagessignal einer Strategie die Bausteine wechselt (levTipsRegime: Markt / 3x IEF / Cash),
  - am Tag der Monatsentscheidung (levGTAA, MR-Rebound): Vorschau mit dem Stand zum letzten Schluss und dem gehaltenen,
  - ein wikifolio vom Bot-Soll abweicht (je weitere 3-%-Stufe, an zwei Abruftagen bestätigt),
  - ein Bot-Handel im wikifolio nicht umgesetzt bzw. nicht gespeichert ist (execwatch.py, ab 17:30 Uhr am Handelstag),
  - ein wikifolio investierbar wird,
  - das wikifolio-Cash bald nicht mehr fuer die Gebuehren reicht (cashwatch.py, 2 Handelstage Vorlauf).
Mit NTFY_TEST=true (Schalter beim „Run workflow“) geht zusaetzlich eine Test-Nachricht raus.
Zustand in data/notify_state.json (verhindert Doppelmeldungen bei 5 Laeufen am Tag). Ohne Secret NTFY_TOPIC wird nur
der Zustand gefuehrt, nichts gesendet. Der erste Lauf meldet nichts, er merkt sich nur den Stand.
"""
import csv, datetime as dt, json, os
from zoneinfo import ZoneInfo

import cashwatch
import execwatch
from send_ntfy import send_ntfy

URL = "https://sin3qz.github.io/Strategies-dashboard/#signale"
NAMES = {"NASDAQ100": "Nasdaq", "BTC": "Bitcoin", "UST_IEF": "UST 7-10y", "GOLD": "Gold", "EM": "EM", "INDIA": "India",
         "TLT_LONG": "UST 7-10y", "EM_SMALLCAP": "EM Small", "EMU_VALUE": "EMU Value", "BONDS_7_10": "UST 7-10y",
         "COMMODITIES": "Rohstoffe", "CASH_USD": "Geldmarkt-Baustein (XEON)"}
LABEL = {"levgtaa": "levGTAA", "mrrebound": "MR-Rebound-GTAA", "1xgtaa": "1xGTAA", "levtips": "levTipsRegime"}
QUIET = (22, 7)        # Nachtruhe (Berlin): keine Hinweise von 22 bis 7 Uhr, sie kommen mit dem ersten Lauf danach
SKIP = {"date", "cash", "vt_factor", "platz1", "held", "cooldown", "btc_date", "btc_final"}


def _num(v):
    """Quote als Zahl; Text (z. B. ein Datum in einer neuen Spalte) -> None statt Abbruch des ganzen Laufs."""
    try:
        return float(v)
    except (TypeError, ValueError):
        return None
TIPS_TEXT = {"MARKET": "Markt (100 % 3x S&P 500)", "IEF": "3x IEF (US-Treasury 7-10y)", "CASH": "Cash (XEON)"}


def _wf_day(dec):
    """Handelstag im wikifolio zur Entscheidung auf den Schluss `dec` (ISO-Datum) als TT.MM.JJJJ."""
    try:
        from tradecal import wf_trade_day
        return wf_trade_day(dt.date.fromisoformat(str(dec)[:10])).strftime("%d.%m.%Y")
    except Exception:
        return "nächsten Handelstag"


def _last(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))[-1]


def _signal(mode, row):
    """-> (Schluessel fuer den Vergleich, lesbarer Text)"""
    if mode == "levtips":
        st = row.get("state") or ("MARKET" if row.get("market") == "1" else "CASH")
        return st, TIPS_TEXT.get(st, st)
    w = sorted(((k, _num(v)) for k, v in row.items() if k not in SKIP and (_num(v) or 0) > 0.0005), key=lambda x: -x[1])
    # Vergleichsschluessel ohne Geldmarkt-Baustein (1xGTAA): er liegt wie Cash in XEON, ein Wechsel nur zwischen beiden
    # ist kein Handel und loest keinen Push aus; der Text nennt ihn trotzdem
    key = "|".join(sorted(k for k, _ in w if k != "CASH_USD")) or "CASH"
    txt = " · ".join(f"{x * 100:.1f} % {NAMES.get(k, k)}".replace(".", ",") for k, x in w) or "100 % Cash (XEON)"
    rest = 1 - sum(x for _, x in w)
    if w and rest > 0.0005:
        txt += f" · {rest * 100:.1f} % Cash (XEON)".replace(".", ",")
    return key, txt


TRACK_STEP = 0.03       # wikifolio vs. Bot-Soll: Hinweis bei jeder weiteren Stufe von 3 % Abweichung (relativ, nach Gebühren)
WF_NAME = {"levgtaa": "LevGTAA", "levtipsregime": "LevTipsRegime"}


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f) if path.endswith(".json") else list(csv.DictReader(f))
    except Exception:
        return default


def tracking_alerts(out_dir, state):
    """wikifolio weicht vom Bot-Soll ab: relativ (1 + wikifolio) / (1 + Bot-Soll nach Gebühren) - 1, wikifolio-Stand je
    Abruftag (letzter Abruf des Tages, meist abends) gegen das Bot-Soll zum Schluss desselben bzw. letzten Handelstags. Meldet, wenn die Abweichung an den letzten 2 Abruftagen
    dieselbe neue 3-%-Stufe erreicht (einmal je Stufe); fällt sie zurück, wird die Stufe still zurückgesetzt."""
    track = _load(os.path.join(out_dir, "tracking.json"), [])
    hist = _load(os.path.join(out_dir, "wikifolio_history.csv"), [])
    out = []
    for key, name in WF_NAME.items():
        t = sorted((r["date"], float(r.get("bot_net") or r["bot"])) for r in track if r.get("key") == key)
        h = {}
        for r in hist:
            if r.get("key") == key and r.get("perf_since_start") not in (None, ""):
                h[r["date"]] = float(r["perf_since_start"])
        days = sorted(h)[-2:]
        if len(days) < 2 or not t:
            continue
        devs, bases = [], []
        for d in days:
            base = [v for td, v in t if td <= d]                 # letzter Abruf des Tages meist abends, nach dem Schluss
            if base:
                devs.append((1 + h[d]) / (base[-1] / 100) - 1)
                bases.append(base[-1])
        if len(devs) < 2:
            continue
        lvl = min(int(abs(x) / TRACK_STEP) for x in devs) if all((x > 0) == (devs[-1] > 0) for x in devs) else 0
        k = f"trk_{key}"
        old = int(state.get(k, 0))
        if lvl > old:
            de = lambda v: f"{v * 100:+.1f} %".replace(".", ",")
            out.append((f"{name}: wikifolio weicht vom Bot-Soll ab",
                        f"wikifolio {de(h[days[-1]])} seit Start, Bot-Soll (nach Gebühren, gleicher Tag) {de(bases[-1] / 100 - 1)}: "
                        f"Abweichung {de(devs[-1])} (an zwei Abruftagen über {lvl * TRACK_STEP * 100:.0f} %).\n"
                        "Mögliche Gründe: Order nicht oder anders ausgeführt, Umschichtung verpasst, Cash/Gebühren, Kursabstand zum "
                        "Handelszeitpunkt. Prüfen: Seite wikifolios (wikifolio vs. Bot-Soll) und Rechner."))
        state[k] = lvl
    return out


def preview_alerts(out_dir, state, now=None):
    """Monatsstrategien (levGTAA, MR-Rebound): am Tag der Monatsentscheidung (Berlin, ab 7 Uhr) eine Vorschau mit dem
    simulierten Signal zum letzten Schluss und dem gehaltenen – damit Zeit bleibt, sich auf den Handel einzustellen."""
    today = (now or dt.datetime.now(ZoneInfo("Europe/Berlin"))).date().isoformat()
    strategies = {r["key"]: r for r in _load(os.path.join(out_dir, "strategies.json"), [])}
    alloc = _load(os.path.join(out_dir, "allocations.json"), [])
    out = []
    for mode, skey in (("levgtaa", "levgtaa"), ("mrrebound", "mrreboundgtaa")):
        s = strategies.get(skey) or {}
        dec = str(s.get("nextDecision") or "")[:10]
        k = f"pre_{mode}_{dec}"
        f = os.path.join(out_dir, f"daily_{mode}.csv")
        if dec != today or state.get(k) or not os.path.exists(f):
            continue
        row = _last(f)
        key, txt = _signal(mode, row)
        held = [a for a in alloc if a.get("strategy") == skey and a.get("asset") != "CASH" and float(a.get("weight") or 0) > 0.0005]
        hkey = "|".join(sorted(a["asset"] for a in held)) or "CASH"
        htxt = " · ".join(f"{float(a['weight']) * 100:.1f} % {NAMES.get(a['asset'], a['asset'])}".replace(".", ",") for a in held) or "100 % Cash (XEON)"
        hrest = 1 - sum(float(a["weight"]) for a in held)
        if held and hrest > 0.0005:
            htxt += f" · {hrest * 100:.1f} % Cash (XEON)".replace(".", ",")
        btc = " (Bitcoin vorläufig)" if row.get("btc_final") in ("0", 0, "False") else ""
        out.append((f"{LABEL[mode]}: Monatsentscheidung heute",
                    f"Heute zum US-Schluss entscheidet {LABEL[mode]} (gehandelt am {_wf_day(today)}).\n"
                    f"Stand Schluss {row['date']}{btc}: {txt}\nGehalten: {htxt}\n"
                    f"-> {'voraussichtlich Umschichtung der Bausteine' if key != hkey else 'voraussichtlich gleiche Bausteine (Gewichte können sich ändern)'}"
                    " – entscheidend ist der Schluss heute; die knappsten Schalter zeigt die Seite Signale."))
        state[k] = True
    return out


def run(out_dir, now=None):
    path = os.path.join(out_dir, "notify_state.json")
    try:
        state = json.load(open(path, encoding="utf-8"))
    except Exception:
        state = {}
    first = not state
    sent, msgs = [], []
    h = (now or dt.datetime.now(ZoneInfo("Europe/Berlin"))).hour
    quiet = h >= QUIET[0] or h < QUIET[1]
    keep = dict(state)                                    # Nachtruhe: Zustand nicht weiterschreiben, damit nichts verloren geht
    for mode in LABEL:
        f = os.path.join(out_dir, f"daily_{mode}.csv")
        if not os.path.exists(f):
            continue
        row = _last(f)
        key, txt = _signal(mode, row)
        old = state.get(mode)
        old_key = "|".join(k for k in str((old or {}).get("key", "")).split("|") if k != "CASH_USD") or "CASH"   # alter Zustand mit Baustein
        if old and old_key != key and old.get("date") != row["date"]:
            msgs.append((f"{LABEL[mode]}: Tagessignal gekippt",
                         f"Simuliertes Signal (Schluss {row['date']}):\n{old.get('text')} -> {txt}\n\n"
                         f"Das ist das Signal, WENN heute gehandelt wuerde; der Bot selbst handelt nach seinem Zeitplan."))
        state[mode] = {"key": key, "text": txt, "date": row["date"]}
    try:
        wfs = json.load(open(os.path.join(out_dir, "wikifolios.json"), encoding="utf-8"))
    except Exception:
        wfs = []
    for w in wfs:
        k = "wf_" + w["key"]
        by_hand = "status" in ((w.get("manual") or {}).get("fields") or [])   # selbst eingetragen (wf_manual.json): kein Push
        if state.get(k) and state[k] != w["status"] and w["status"] == "Investierbar" and not by_hand:
            msgs.append((f"wikifolio {w['name']} ist investierbar", f"{w['name']} ({w['symbol']}) ist jetzt investierbar.\n{w['url']}"))
        state[k] = w["status"]
    msgs += tracking_alerts(out_dir, state)
    msgs += preview_alerts(out_dir, state, now)
    try:
        msgs += execwatch.alerts(out_dir, state, now)                 # Bot-Handel im wikifolio umgesetzt?
    except Exception as e:
        print("Ausführungskontrolle nicht gelaufen:", e)
    if quiet and not first:
        if msgs:
            print(f"Nachtruhe ({h} Uhr): {len(msgs)} Hinweis(e) kommen mit dem ersten Lauf ab {QUIET[1]} Uhr")
        state = keep
    elif not first:
        for title, body in msgs:
            ok = send_ntfy(title, body + "\n\n" + URL, tags="chart_with_upwards_trend")
            sent.append((title, ok))
    try:
        # nachts: cash_watch.json aktualisieren, aber nicht melden und den Meldezustand nicht weiterschreiben
        sent += cashwatch.run(out_dir, dict(state) if quiet else state, send=None if quiet else send_ntfy)
    except Exception as e:
        print("Cash-Waechter nicht gelaufen:", e)
    if (os.environ.get("NTFY_TEST") or "").lower() == "true":
        ok = send_ntfy("Dashboard: Test-Nachricht", "ntfy funktioniert – so sehen die Hinweise des Dashboards aus.\n\n" + URL,
                       tags="white_check_mark")
        sent.append(("Test-Nachricht", ok))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
    return sent

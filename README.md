# Strategien & wikifolios — Dashboard

Öffentliche Seite (GitHub Pages): **https://sin3qz.github.io/Strategies-dashboard/**

Zeigt die Bots **levGTAA · MR-Rebound-GTAA · levTipsRegime · 1xGTAA** und die wikifolios
**LevGTAA (WFXLEVGTAA)** und **LevTipsRegime (WFXTIPSREG)**. Keine Anlageberatung.

## Bereiche
- **wikifolios** (Startseite) – je wikifolio (LevGTAA, LevTipsRegime) alle Kennzahlen von wikifolio.com (Performance, Monat, High-Watermark,
  Watchlistings, Rangliste, Gebühren, investiertes Kapital, Investierbarkeit), Bot-Soll mit Produkt und ISIN, deine
  Ist-Allokation, levTipsRegime-Abstand zur Linie; dazu Monatsperformance und wikifolio vs. Bot-Soll seit Start.
- **Signale** – je Bot (levGTAA, levTipsRegime, 1xGTAA, MR-Rebound-GTAA) Aufbau & Parameter (Idee, Bausteine mit Signal und
  ISIN, Auswahl, Gewichtung, Risiko, Zeitplan), die gehaltene Position und das Tagessignal
  („wenn heute gehandelt würde“; levGTAA/MR-Rebound: jeder Tag wie ein Monatsletzter, 1xGTAA/levTipsRegime ohne Cooldown),
  jeweils mit Produkt und ISIN, Abweichung, Verlauf seit 2025, Zeitbalken der gehaltenen Position, Signaltabelle des Bots;
  je Strategie **Abstand zur Kipp-Schwelle** (welche Werte am knappsten vor einem Wechsel stehen, mit Puffer bzw. fehlendem Abstand;
  „knapp“ unter 1 %), dazu „So laufen die Bots“ (Läufe, Datenprüfung, Meldungen), die Liste der Signalwechsel, der
  **Kursabgleich mit zweiter Quelle** und der levGTAA-Allokationsverlauf.
- **Performance** – Equity der Strategien und deiner Mischungen (Mix A = 1/3 levTipsRegime + 2/3 levGTAA, Mix B = je 1/3
  levTipsRegime, 1xGTAA, levGTAA) mit den gehandelten Produkten in EUR, Kennzahlen,
  Monatsrenditen, Korrelation, **Drawdown-Verlauf** (Abstand zum eigenen bisherigen Hoch je Strategie, mit Datum des
  letzten Hochs und tiefstem Stand; `dashboard-data/equity.py`, `data/risk.csv`: `dd_`, `hd_` = Tage seit dem Hoch), **Vola der letzten 12 Monate** im Zeitverlauf
  (Standardabweichung der letzten 252 Tagesrenditen × √252, mit niedrigster und höchster; `vol_`) und
  **Rendite je Kalenderjahr** (Neujahr bis Silvester ab 2015, laufendes Jahr bis zum letzten Kurs, Jahre im Plus; auf der
  Seite aus den Monatsrenditen verkettet). Tooltips aller Charts: Maus darüber oder antippen; auf dem Handy bleiben
  sie stehen, waagerecht wischen verschiebt den Tag, Tippen außerhalb schließt sie.
- **Rechner** – nur für deine wikifolios: Stückzahlen eintragen → Ist-Allokation, Ziel (Bot-Soll oder Tagessignal) mit
  Cash-Puffer für die wikifolio-Gebühren, Order in ganzen Stück. Positionen optional für alle Geräte in
  `data/wikifolio_holdings.json` speichern.
- **Push** – ntfy-Meldungen (Secret `NTFY_TOPIC`), Liste unter „Cash-Wächter und Push“.
- **App** – auf dem Handy „Zum Home-Bildschirm“: öffnet sich wie eine App, zeigt offline den letzten Stand.
- **Studien** – `studien/STUDIE.md`: Robustheit levGTAA, levTipsRegime (inkl. IEF) und 1xGTAA mit Empfehlungen.

## Datenstatus und Rückfallebenen
Oben auf jeder Seite zeigt ein Punkt den Datenstatus (grün = alles aktuell, gelb = Hinweis oder letzter Stand, rot =
überfällig oder Fehler). Ein Klick öffnet die Liste aller Quellen mit Status, Datenstand, letztem Erfolg, Weg und Grund
(`data/health.json`). Rückfallebenen beim Abruf:
1. jede Anfrage bis zu 3 Versuche mit Pause,
2. Bot-Dateien über Ersatzwege (GitHub-API, jsDelivr-Spiegel), Bot-Code notfalls als Tarball,
3. fällt eine Quelle trotzdem aus, bleibt nur ihr letzter gültiger Stand (die anderen werden aktualisiert); fällt das
   Tagessignal einer Strategie aus, rechnet die Performance mit ihren zuletzt gesicherten Entscheidungen
   (`data/cache/decisions_*.csv`, ebenso für die 1xGTAA-Historie vor 08/2022 und 3xGTAA) weiter und nennt das im
   Datenstatus – die anderen Strategien bleiben aktuell,
4. zweiter Durchgang für ausgefallene Quellen nach 150 s; Ausnahme wikifolio.com: lehnt die Seite den automatischen
   Abruf ab (Bot-Schutz), wird nicht wiederholt und im normalen wikifolio-Takt (unten) neu versucht. Bis dahin zeigen die
   wikifolio-Karten ein gelbes Badge „Stand TT.MM.“, die Statuszeile nennt Grund und nächsten Abruf, und der Vergleich
   wikifolio vs. Bot-Soll nimmt das Bot-Soll vom Stichtag der wikifolio-Kennzahlen. Was der Abruf in dieser Zeit nicht
   liefern kann (Status „investierbar“, Emissionsdatum, ISIN), trägt der Trader in `dashboard-data/wf_manual.json` ein;
   sobald der Abruf wieder geht, haben dessen Werte Vorrang und die Datei ergänzt nur noch leere Felder,
5. bricht der ganze Lauf ab, Neustart nach 5 Minuten (GitHub schickt bei endgültigem Fehlschlag eine E-Mail); der Neustart
   zählt nicht als weiterer gestörter Lauf,
6. nächster stündlicher Lauf; nach 3 gestörten Läufen in Folge ein ntfy-Push mit dem Grund, nach der Erholung ein zweiter,
7. Totmannschalter: bleiben die Läufe ganz aus (Zeitplan deaktiviert, Action hängt), meldet sich healthchecks.io (optional, unten),
8. im Browser: je Datei 3 Ladeversuche; ohne Netz zeigt die Seite den zuletzt gespeicherten Stand und sagt das.
Der Zeitgeber prüft bei jedem Lauf auch das Token: ungültig oder Ablauf in höchstens 14 Tagen → Hinweis im Datenstatus und
ein ntfy-Push.
Die Seite erkennt außerdem, wenn die Action überfällig ist (GitHub startet geplante Läufe teils Stunden später).

## Pünktliche Läufe (empfohlen)
GitHub startet geplante Läufe oft Stunden später (Oktober 2026: Bot-Lauf 05:17 UTC kam um 10:40–11:25 UTC) oder lässt
sie aus. Deshalb gibt es einen **Zeitgeber**: Jede Dashboard-Aktualisierung stößt zwischen 05:15 und 21:30 UTC jeden Bot
an, der heute noch nicht erfolgreich gelaufen ist (`dashboard-data/kick_bots.py`, Ergebnis im Datenstatus). Pünktlich wird
das mit einem externen Anstoß der Aktualisierung:
1. **Ein Token für alles:** GitHub → Settings → Developer settings → Personal access tokens → Fine-grained tokens →
   Generate new token. Repository access: Strategies-dashboard, levgtaa-signalbot, levtipsregime-signalbot,
   1xgtaa-signalbot, mrreboundgtaa-signalbot. Permissions: **Actions: Read and write**, **Contents: Read and write**.
2. Im Repo Strategies-dashboard: Settings → Secrets and variables → Actions → Secret **`PAT_PUSH`** = dieses Token.
3. https://cron-job.org (kostenlos): Cronjob mit URL
   `https://api.github.com/repos/Sin3qz/Strategies-dashboard/actions/workflows/refresh-dashboard.yml/dispatches`,
   alle 30 Minuten, Methode POST, Header `Authorization: Bearer <Token>`, `Accept: application/vnd.github+json`,
   `Content-Type: application/json`, Body `{"ref":"main"}`. Antwort 204 = ok.

**cron-job.org am schnellsten:** „Cronjob erstellen“ → unten **„CURL-Befehl importieren“** → diesen Befehl einfügen
(Token einsetzen) → Import; danach Terminplan „Alle 30 Minuten“ und **Testlauf** (Antwort 204):
```
curl -X POST -H "Authorization: Bearer DEIN_TOKEN" -H "Accept: application/vnd.github+json" -H "Content-Type: application/json" -d '{"ref":"main"}' https://api.github.com/repos/Sin3qz/Strategies-dashboard/actions/workflows/refresh-dashboard.yml/dispatches
```

**Wenn cron-job.org selbst Fehler bekommt** (z. B. Token abgelaufen, Antwort 401): im Cronjob unter „Benachrichtigungen“
„Bei Fehlschlag der Ausführung“ einschalten (E-Mail von cron-job.org).

## Totmannschalter (healthchecks.io, empfohlen)
Alle Meldungen oben kommen aus der Action selbst – läuft sie gar nicht mehr, meldet sie auch nichts. Dafür:
1. https://healthchecks.io (kostenlos) → Konto → **Add Check**: Name „Dashboard“, Schedule **Period 1 hour**, **Grace 3 hours**
   (nachts und am Wochenende laufen weniger Aktualisierungen; mit cron-job.org alle 30 min reicht auch Grace 1 hour).
2. Unter **Integrations** E-Mail und/oder **ntfy** (gleiches Topic wie oben) einschalten.
3. Die Ping-URL des Checks (`https://hc-ping.com/…`) im Repo Strategies-dashboard als Secret **`HC_PING_URL`** hinterlegen.
Jeder Lauf meldet sich dann am Ende (Schritt „Lebenszeichen an healthchecks.io“; ein fehlgeschlagener Lauf meldet `/fail`).
Bleibt das Lebenszeichen länger als Period + Grace aus, schickt healthchecks.io eine Nachricht. Ohne Secret wird der Schritt
übersprungen.

## wikifolio-Kurs bei Sperre von wikifolio.com
wikifolio.com lehnt automatische Abrufe derzeit ab; das Dashboard umgeht das nicht (höchstens alle 2 Stunden ein normaler
Versuch). Solange die Sperre besteht, kommen **Kurs, Wertentwicklung (seit Start, Jahr, 30 Tage), Höchststand und max.
Verlust** von **Lang & Schwarz Exchange** (ls-tc.de, Handelsplatz des Emittenten; robots.txt erlaubt den Abruf): Mitte aus
Geld und Brief der Zertifikate DE000LS9WAN2 (LevGTAA) und DE000LS9WC13 (LevTipsRegime), Bezugsverhältnis 1:1 zum
wikifolio-Index. Ein Abruf je wikifolio und Lauf, ehrlicher User-Agent, Prüfung auf ISIN und Plausibilität. Die übrigen
Kennzahlen (Rangliste, Volatilität, Kapital …) bleiben vom letzten wikifolio-Stand; die Karte zeigt „Kurs L&S“ mit Details.
In `data/wikifolio_history.csv` stehen diese Tage mit `src=ls`; sobald wikifolio.com wieder liefert, hat es Vorrang.

## Kursabgleich mit zweiter Quelle
Alle Bots rechnen nur mit Yahoo-Kursen. `dashboard-data/pricecheck.py` vergleicht bei jedem Lauf die Yahoo-Schlusskurse der
letzten 10 Handelstage jedes Signalwerts mit einer zweiten Quelle:
- Nasdaq-100 (^NDX) mit **FRED** (St. Louis Fed, Reihe NASDAQ100), Toleranz 0,1 %;
- S&P 500 Total Return (^SP500TR) über die Tagesrendite mit FRED SP500, Toleranz 0,1 % (größte Differenz 2022–2026: 0,036 %);
- Bitcoin mit **Coinbase** (UTC-Tagesschluss), Toleranz 1 %;
- alle übrigen (US-ETFs, Gold-Future, Sensex, Xetra) mit der **zweiten Bibliothek** (yfinance gegen yahooquery), Toleranz
  0,01 %. Das findet Fehler beim Abruf und Einlesen (verschobene Tage, Lücken, falsche Bereinigung), nicht aber Fehler in
  Yahoos Daten selbst – dafür gibt es keine frei abrufbare unabhängige Quelle (Nasdaq.com sperrt automatische Abrufe und
  wird nicht mehr abgefragt). Sensex: yahooquery 2.x verschiebt ^BSESN seit 24.10.2022 um einen Handelstag (bekannter
  Fehler, siehe unten); solange yahooquery 2.x im Einsatz ist, ist dieser Vergleich ausgesetzt.
Ergebnis in `data/price_check.json`, Karte „Kursabgleich“ auf der Seite Signale und Zeile im Datenstatus; Abweichung oder
fehlender Yahoo-Schluss → ntfy-Push (einmal je Wert und Tag).

## Yahoo-Bibliotheken (robust gegen Updates)
Bots und Dashboard laden Kurse über `yahoo_compat.py` (gleiche Datei in allen fünf Repos: hier `dashboard-data/`, in den
Bots `strategies/`): zuerst **yfinance**, fällt das aus oder liefert Unplausibles, **yahooquery** (2.x mit `Ticker` und
3.x mit `Client` werden beide erkannt). Ein Rückfall steht in den `dataWarnings` der Bots und im Datenstatus.
- **Feste Versionen:** alle Workflows installieren genau die Versionen aus `dashboard-data/yahoo_pins.txt` (die Bots lesen
  die Datei von main dieses Repos); fehlt sie, gelten feste Rückfallwerte, scheitert die Installation, die letzte bekannte
  gute Spanne. Ein neues Release kann so nie unbemerkt einen Lauf brechen (wie yahooquery 3.0 am 29.12.2026).
- **Wächter:** `.github/workflows/yahoo-watch.yml` (samstags 04:23 UTC und von Hand) mit `dashboard-data/yahoo_watch.py`:
  neue Version bei PyPI → frühestens nach 7 Tagen in getrennten Umgebungen gegen die bisherige getestet (25 Ticker, ganze
  Historie, bereinigt und unbereinigt, Kursabfrage). Gleiche Kurse → wird in `yahoo_pins.txt` übernommen, sonst abgelehnt
  (Grund in `data/yahoo_watch.json`). Datenstatus-Zeile „Yahoo-Bibliotheken“: installierte Versionen, Rückfälle, Ergebnis.
- **Selbsttest:** `tests/yahoo_libs.py` (im Gesamtlauf) vergleicht beide Bibliotheken über die ganze Historie.
- **Bekannter Fehler:** yahooquery 2.x schiebt die Diwali-Sondersitzung vom 24.10.2022 (18:15 Ortszeit) auf den 25.10.;
  dadurch liegt ^BSESN ab dort einen Handelstag zu spät und der jüngste Schluss fehlt. yfinance und yahooquery 3.x sind
  richtig. Eingetragen in `yahoo_compat.KNOWN`.

## Selbsttest
`.github/workflows/selftest.yml` läuft bei jedem Pull Request, sonntags 09:17 UTC und von Hand:
- **Schnelltest:** Skripte übersetzbar, `index.html` aus `page.html`/`shell.html` gebaut, Offline-Tests der Logik
  (`tests/test_units.py`: Kursabgleich, Pushes, Token, Einmal-Hinweise), Datenprüfung (`tests/check_data.py`) und
  Browser-Test (`tests/smoke.js`: jede Seite auf Handy und Desktop, keine Skriptfehler, kein „NaN“, kein Querscrollen).
- **Gesamtlauf:** `refresh.py` wie in der Action (ohne Push, ohne Bot-Anstoß, ohne Commit), danach Datenprüfung,
  **Signal-Abgleich** (`tests/verify_signals.py`: Tagessignal = Monatsentscheidung, gehaltene Position = Statusdatei des
  Bots, alle Werte der Herleitung unabhängig aus Yahoo nachgerechnet) und Browser-Test auf den frischen Daten; dazu `tests/yahoo_libs.py` (beide Yahoo-Bibliotheken gleich).
Lokal: `python3 -m unittest discover -s tests`, `python3 tests/check_data.py`, `node tests/smoke.js`,
`python3 tests/verify_signals.py <Arbeitsordner von refresh.py>`.
Die vier Bot-Repos haben einen eigenen Selbsttest (`selftest.yaml`, `tests/selftest.py`): Bot-Lauf ohne Secrets,
Statusprüfung und Vergleich mit dem Stand von `main` auf denselben Kursen (Signal, Gewichte, Termine).

## Ausführungskontrolle
`dashboard-data/execwatch.py` vergleicht nach jedem Bot-Handel deinen zuletzt gespeicherten wikifolio-Stand (Rechner →
„Auf GitHub speichern“) mit dem Bot-Soll. Umschichtungsbedarf = halbe Summe der absoluten Gewichtsdifferenzen je Baustein
(Bitcoin-Produkte zusammen, Geldmarkt + Cash = Cash). Über 10 Prozentpunkte ab 17:30 Uhr am Handelstag: eine
ntfy-Erinnerung je wikifolio und Handelstag. Anzeige auf der Seite wikifolios („Umsetzung Bot-Handel“), Ergebnis in
`data/execution.json`. Ohne gespeicherten Stand: „unbekannt“, keine Meldung.

## Positionen dauerhaft speichern
Im Tab **Rechner** Stückzahlen und Cash (auch negativ) eintragen → **„Auf GitHub speichern“**. Der Knopf startet den
Workflow `save-holdings.yml` (Token: Fine-grained, nur Strategies-dashboard, **Actions: Read and write** – dasselbe wie bei
cron-job.org; es bleibt nur im Browser). Der Workflow prüft die Eingabe, schreibt `data/wikifolio_holdings.json`, hängt den
Stand an `data/holdings_log.csv` an (Verlauf im Rechner) und rechnet das Dashboard neu. Nach jedem Handel bzw. zum
Monatswechsel speichern; der Cash-Wächter rechnet nur mit gespeicherten Ständen nach dem letzten Bot-Handel.
Cash-Baustein: Geldmarkt-ETF Xtrackers II EUR Overnight Rate Swap 1C (XEON, LU0290358497); der Rechner legt den
Bot-Cash-Anteil (abzüglich Gebühren-Puffer) dort an (Schalter „Bot-Cash im Geldmarkt-ETF halten“).

## Cash-Wächter und Push (ntfy)
Secret **`NTFY_TOPIC`** im Repo Strategies-dashboard (gleiches Topic wie bei den Bots). Das Dashboard meldet:
- gekipptes Tagessignal (1xGTAA nicht, wenn nur Geldmarkt-Baustein und Cash tauschen),
- **Vorschau am Tag der Monatsentscheidung** (levGTAA, MR-Rebound): simuliertes Signal zum letzten Schluss gegen die gehaltene
  Position – Wechsel wahrscheinlich oder nicht (Bitcoin ggf. vorläufig),
- **wikifolio weicht vom Bot-Soll ab:** relativ (1 + wikifolio) / (1 + Bot-Soll nach Gebühren) − 1 an zwei Abruftagen in
  Folge über einer neuen 3-%-Stufe (einmal je Stufe),
- **Bot-Handel nicht umgesetzt** (Ausführungskontrolle, `dashboard-data/execwatch.py`): ab 17:30 Uhr am Handelstag weicht dein
  zuletzt gespeicherter Stand (Werte aus `data/holdings_log.csv`) um mehr als 10 Prozentpunkte vom Bot-Soll ab – einmal je
  wikifolio und Handelstag; Stand auf der Seite wikifolios unter „Ist im wikifolio“,
- **Kursabgleich auffällig** (siehe oben), **Token** ungültig oder läuft bald ab, Aktualisierung gestört / wieder in Ordnung,
- wikifolio investierbar, **Cash-Puffer fast leer** (Reserve für die nächsten 2 Handelstage reicht nicht mehr) bzw. **negativ**.
Nachtruhe 22–7 Uhr (Berlin): Hinweise kommen mit dem ersten Lauf danach. Der Cash-Wächter (`dashboard-data/cashwatch.py`) rechnet ab deinem gespeicherten Cash (ohne Eingabe: „unbekannt“, keine
Annahmen) die Zertifikategebühr je Tag und die Performancegebühr bei jedem neuen Hoch ab (zieht wikifolio auch vor der
Emission schon simulativ ab). Geldmarkt-ETF zählt als Anlage, nicht als Cash.
Test: *Run workflow* mit Haken **„Test-Nachricht an dein ntfy-Topic senden“**; der Datenstatus zeigt die Zeile „Push (ntfy)“.

## Alle Signale jetzt neu rechnen (von Hand)
Nur im Repo **Strategies-dashboard**: *Actions → Dashboard-Daten aktualisieren → Run workflow*. Ohne Haken stößt der Lauf
die Bots an, die heute noch nicht gerechnet haben; mit Haken **„Alle vier Bots jetzt neu rechnen lassen“** rechnen alle
vier sofort neu (Bots, die gerade laufen, werden übersprungen). Der Lauf wartet, bis die Bots fertig sind (höchstens 8 min),
und übernimmt ihr Ergebnis gleich in die Seite. In den einzelnen Bot-Repos musst du nichts starten.

## Wie es sich aktualisiert
Die GitHub Action `.github/workflows/refresh-dashboard.yml` läuft werktags stündlich (05:41–21:41 UTC) und am Wochenende 3×
und kann unter *Actions → Dashboard-Daten aktualisieren → Run workflow* auch von Hand gestartet werden. Sie
1. liest `status_*.json` und `history_levgtaa.txt` der Bot-Repos (öffentlich, Branch `main`),
2. rechnet das Tagessignal mit dem Code der Bot-Repos auf Yahoo-Kursen (`dashboard-data/daily_signals.py`),
3. liest die wikifolio-Kennzahlen aus den Seitendaten von wikifolio.com und hängt sie an `data/wikifolio_history.csv` an –
   schonend: tagsüber höchstens alle 2 Stunden, einmal ab 22:15 Uhr (Stand zum Handelsende), nachts bis 7 Uhr gar nicht,
4. rechnet die Performance (`equity.py`) und gleicht die Signal-Kurse mit einer zweiten Quelle ab (`pricecheck.py`),
5. schickt fällige Hinweise (ntfy), committet `data/` und meldet sich bei healthchecks.io (falls eingerichtet).
Fällt eine Quelle aus, bleibt deren letzter gültiger Stand stehen und die Seite nennt den Fehler.

Die Seite lädt die Dateien aus `data/` beim Öffnen, alle 10 Minuten und beim Zurückkehren in den Tab.

Optional: ein Secret **`PAT_PUSH`** (wie in den Bot-Repos) lässt die Action in deinem Namen pushen; dann deaktiviert
GitHub den Zeitplan auch nach 60 Tagen ohne eigene Commits nicht.

## Dateien
- `index.html` – wird von `dashboard-data/build_page.py` aus `dashboard-data/page.html` (Seite) und
  `dashboard-data/shell.html` (Design + kleine Laufzeit) gebaut. Nach Änderungen: `python3 dashboard-data/build_page.py`.
- `dashboard-data/refresh.py` – baut alle Dateien in `data/` neu (lokal: `python3 dashboard-data/refresh.py`).
- `classic.html` – die bisherige Signal-Ansicht, lädt direkt die Bot-Repos.

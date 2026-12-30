# 1xGTAA: Validierung der finalen Regel (Stand 05.12.2026)

**Kurz:** Die Regel ist sauber umgesetzt. Bot-Code, unabhängige Engine und die Produkt-Simulation des Dashboards stimmen überein. Die Regel liegt mitten auf einem flachen Plateau. Keine geprüfte Abwandlung ist signifikant besser.

Gegenüber Buy & Hold ist der Vorteil über 1997–2026 signifikant. Ab 2008 ist er nicht signifikant und zeigt sich vor allem in kleineren Verlusten. Drei Dinge tragen die Regel: der Cooldown, die kurzen Lookbacks (1/3/6/12) und die Verteilung auf zwei Plätze. Die Feinparameter sind dagegen nebensächlich. Das größte Risiko sind Handelskosten: Der Umschlag liegt bei rund 1.450 % pro Jahr.

Skripte: `festlegung2911/viertrechnung/korb/validierung/`

| Skript | Inhalt |
|---|---|
| `validate.py` | Langhistorie, Benchmarks, Teilperioden, Krisen, Robustheit, Plateau, Bootstrap |
| `mmcheck.py` | Geldmarkt und Cash |
| `agree.py` | Abgleich mit dem Bot-Code |

Die Datenketten stammen aus `korb/basket.py`.

## Regel (Bot ab 30.11.2026)

- **Bausteine:** sechs Risiko-Bausteine (Nasdaq 100, EM Small Caps, EMU Value, UST 7–10y, Gold, Rohstoffe) plus ein Geldmarkt-Baustein als Hürde. Die Hürde wird mit US-T-Bills (BIL, USD) bewertet und in XEON gehalten.
- **Momentum:** Summe der 1/3/6/12-Monatsrenditen (21 Handelstage je Monat), gerechnet auf USD-Kursen.
- **Trend:** SMA10 > SMA160.
- **Auswahl:** feste Plätze 40/60 für die Top 2 nach Momentum. Ein Platz wird nur gefüllt, wenn Trend positiv und Momentum > 0; sonst geht sein Anteil in Cash = XEON (kein Nachrücken).
- **Ablauf:** tägliche Entscheidung, 10 Handelstage Sperre nach jedem Wechsel, Handel zum Schluss des Folgetags.
- **Kosten:** 0,1 % je umgeschichtetem Euro.
- **Bewertung:** in EUR; Sharpe gegen den Euro-Geldmarkt.

## 1. Implementierung

**Bot-Code gegen unabhängige Engine** auf denselben Bot-Kursen (08/2022–12/2026, 1.079 Tage):

| Parameter | Tage mit abweichender Zielallokation | Wechsel |
|---|---|---|
| S10/L160 | 0 | 49 |
| S8/L150 | 0 | 51 |

Die Live-Konfiguration mit Stichtag 27.11.2026 stimmt an allen 879 Tagen mit `history_1xgtaa.txt` überein.

**Dashboard-Simulation gegen Engine.** Das Dashboard rechnet mit echten Produkten in EUR und den Entscheidungen des Bots. Die Engine nutzt Proxy-Ketten und eigene Entscheidungen. Verglichen wurde 12/2014–11/2026:

| | CAGR | MaxDD |
|---|---|---|
| Dashboard | 15,1 % | −16,5 % |
| Engine | 14,5 % | −18,1 % |

- Wochenrenditen korrelieren mit 0,87.
- Jahresrenditen weichen im Mittel um rund 3 Pp ab (Produkt- und Proxy-Unterschiede).

## 2. Langhistorie gegen Benchmarks (EUR, ohne Kosten bei den Benchmarks)

Zwei Fenster:

- **1997–2026:** Proxy-Korb mit EM breit und EMU Value (Fama-French Europe Value).
- **11/2008–2026:** Bot-Korb.

Benchmarks: 6 Bausteine gleichgewichtet (monatlich rebalanciert), S&P 500 TR in EUR, 60/40 S&P/UST 7–10. Die Sharpe-Differenz ist gepaart per Block-Bootstrap getestet (Block 126 Tage, 1.000 Ziehungen); p ist einseitig.

**1997–2026**

| | CAGR | Vola | Sharpe | MaxDD | Calmar | schlechtestes Jahr | Jahre > 0 | Sharpe-Diff (p) |
|---|---|---|---|---|---|---|---|---|
| **1xGTAA** | **15,4 %** | 15,8 % | **0,88** | **−24,7 %** | **0,62** | −9,2 % (2011) | 97 % | |
| Gleichgewicht 6 | 8,7 % | 12,8 % | 0,59 | −35,5 % | 0,25 | −23,7 % | 80 % | +0,29 (0,031) |
| S&P 500 | 10,4 % | 20,6 % | 0,50 | −63,8 % | 0,16 | −33,9 % | 80 % | +0,38 (0,009) |
| 60/40 | 8,5 % | 13,3 % | 0,56 | −37,4 % | 0,23 | −22,1 % | 77 % | +0,33 (0,035) |

**11/2008–2026**

| | CAGR | Vola | Sharpe | MaxDD | Calmar | schlechtestes Jahr | Jahre > 0 | Sharpe-Diff (p) |
|---|---|---|---|---|---|---|---|---|
| **1xGTAA** | 14,1 % | 14,2 % | **0,96** | −21,1 % | **0,67** | −15,4 % (2011) | 95 % | |
| Gleichgewicht 6 | 9,9 % | 11,6 % | 0,82 | −23,6 % | 0,42 | −7,8 % | 74 % | +0,13 (0,23) |
| S&P 500 | 14,9 % | 19,2 % | 0,79 | −33,6 % | 0,44 | −14,5 % | 89 % | +0,17 (0,19) |
| 60/40 | 10,6 % | 12,3 % | 0,83 | −18,8 % | 0,56 | −11,9 % | 84 % | +0,13 (0,27) |

**Bootstrap-90 %-Band der Strategie**

| Fenster | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| 1997+ | 11–20 % | 0,65–1,12 | −33 bis −21 % |
| 2008+ | 9–19 % | 0,65–1,25 | −28 bis −14 % |

Ein realistischer künftiger Maximalverlust liegt bei 25–35 %, nicht bei den −16 % aus 2014–2026.

**Teilperioden** (Sharpe 1xGTAA / Gleichgewicht 6 / S&P):

| Periode | 1xGTAA | Gleichgewicht 6 | S&P |
|---|---|---|---|
| 1997–2002 | 0,86 | 0,27 | 0,27 |
| 2003–2007 | 0,91 | 0,96 | 0,26 |
| 2008–2012 | 0,52 | 0,41 | 0,23 |
| 2013–2019 | 1,09 | 0,64 | 1,14 |
| 2020–2026 | 1,02 | 0,85 | 0,70 |

Schwach war 2008–2012 (Bot-Korb 0,52 gegen 0,96 beim Gleichgewicht; 2011 −15 %). Seitwärtsmärkte mit schnellen Trendwechseln sind die Schwäche jeder Trendregel.

**Krisen** (Rendite im Fenster, 1xGTAA / S&P):

| Krise | 1xGTAA | S&P |
|---|---|---|
| Dotcom 2000–02 | −3,9 % | −48,3 % |
| Finanzkrise | +27,0 % | −49,5 % |
| Euro-Krise 2011 | −3,4 % | −9,2 % |
| Covid | −15,9 % | −33,1 % |
| 2022 | +8,0 % | −11,4 % |
| April 2025 | −4,4 % | −21,9 % |

Bei schnellen Crashs wie Covid greift die Regel erst spät.

## 3. Robustheit

Alle Abwandlungen sind am Punkt 10/160 gerechnet. Angegeben ist die Sharpe-Differenz zur finalen Regel, z aus dem gepaarten Bootstrap.

| Abwandlung | 1997+ | 2008+ | Urteil |
|---|---|---|---|
| Kosten 0,3 % / 0,5 % | −0,20 / −0,39 | −0,21 / −0,43 | **größtes Risiko** |
| Handel 1 / 2 Tage später | −0,03 / −0,04 | +0,01 / −0,03 | unkritisch |
| Cooldown 0 | −0,26 (z −3,1) | −0,27 (z −2,1) | Cooldown trägt |
| Cooldown 5 / 15 / 20 | −0,09 / −0,03 / −0,03 | +0,07 / +0,02 / 0,00 | 10 im Plateau |
| Tilt 50/50 | −0,02 | +0,04 | gleichwertig |
| Tilt 60/40 (umgekehrt) | −0,09 | −0,02 | etwas schlechter |
| Top 1 mit 100 % | −0,33 (z −3,2) | −0,25 | deutlich schlechter |
| Top 3 je 1/3 | −0,03 | −0,09 | etwas schlechter |
| Lookbacks 3/6/12 | −0,13 (z −2,0) | −0,12 (z −1,9) | schlechter |
| Lookback 12 | −0,20 (z −2,1) | −0,30 (z −2,4) | schlechter |
| Lookbacks 6/12 / 1/3/6 | −0,13 / −0,04 | −0,09 / −0,13 | schlechter |
| Trend Kurs > SMA160 | −0,03 | −0,05 | gleichwertig |
| Geldmarkt-Baustein = Cash (keine Scheinwechsel) | −0,01 | −0,01 | gleichwertig; seit 30.12.2026 umgesetzt (Logikkorrektur, Abschnitt 4) |

Kosten im Detail:

- Die Regel wechselt etwa 15-mal pro Jahr. Der Umschlag liegt bei rund 1.450 % pro Jahr.
- 0,1 % je Euro und Seite entspricht etwa 0,2 % pro Hin- und Rückweg. Das ist für liquide Xetra-ETFs realistisch (Spread plus Gebühr).
- Bei 0,3 % liegt die Strategie nur noch auf Benchmark-Niveau (Sharpe 0,69–0,74).
- Für kleine Depots sind feste Ordergebühren pro Trade entscheidend. Ein Broker mit niedriger Fixgebühr und Limit-Orders zur Xetra-Hauptzeit ist Pflicht.

**Plateau** (Sharpe über SMA kurz 1–30 × lang 100–250, 56 Punkte):

| Fenster | Spanne | Median | 10/160 |
|---|---|---|---|
| 1997+ | 0,76–0,93 | 0,87 | 0,88 |
| 2008+ | 0,81–1,00 | 0,94 | 0,96 |

Die gewählte Stelle ist nicht herausgepickt. Nur sehr kurze Lang-SMA (100) fallen ab.

## 4. Geldmarkt im Korb und Cash

Varianten als Mittel der Nachbarschaft S 8/10/12 × L 150/160/170, Sharpe-Differenz zu A:

| Variante | 1997+ | 2008+ | 2014+ |
|---|---|---|---|
| **A final: Signal BIL (USD), Baustein und Cash in XEON** | **0,898** | **0,977** | **1,019** |
| A' Baustein = Cash (keine Scheinwechsel) | −0,011 | −0,005 | +0,006 |
| B gehalten USD-Geldmarkt (bis 11/2026) | −0,025 | −0,033 | −0,033 |
| C Baustein USD-Geldmarkt, leere Plätze XEON | −0,004 | +0,004 | −0,022 |
| D ohne Geldmarkt-Baustein | −0,007 | −0,011 | −0,003 |
| E Hürde Euro-Zins (in USD) | −0,049 | −0,002 | +0,006 |
| F alle Signale in EUR | −0,089 | −0,077 | −0,111 |

**Wie oft die Hürde greift:** Der Baustein belegt an rund 5 % der Tage einen Platz. Leere Plätze gibt es an rund 9 % der Tage. Im Mittel liegen 8 % in XEON, zu 100 % in XEON ist die Strategie an 1–3 % der Tage.

**Bewertung:**

- Kein Unterschied ist signifikant (|z| ≤ 1,6).
- Die gewählte Variante A ist in jedem Fenster die beste oder gleichauf.
- USD-Geldmarkt halten (B) und EUR-Signale (F) sind in allen drei Fenstern schlechter.
- Die Hürde bringt wenig, schadet aber nie (D ≈ A).
- Die Wahl folgt daher der Logik: Die Hürde wird in der Signalwährung USD gemessen, Cash wird für einen Euro-Anleger in Euro gehalten.

**Scheinwechsel:** Ein Wechsel nur zwischen Geldmarkt-Baustein und Cash ist seit XEON kein Handel mehr. Bis 29.12.2026 hat der Bot ihn trotzdem gemeldet und den Cooldown gestartet, zuletzt am 17.12.2026 (Cash → 60 % Geldmarkt-Baustein; Sperre bis 31.12., ohne echten Handel).

**Logikkorrektur 30.12.2026:** Der Platz des Geldmarkt-Bausteins zählt jetzt als Cash (`mm_as_cash` im Bot). Ein Tausch nur zwischen beiden ist keine Änderung: keine Meldung, kein Cooldown. Nachgerechnet mit dem Bot-Code auf Ersatzreihen 1997–2026 (EUR, 0,1 % je Seite, Kosten nur bei echtem Handel):

| | 1997+ | 2008+ | 2014+ |
|---|---|---|---|
| Sharpe Nachbarschaft heute → ohne Schein-Sperre | 0,867 → 0,876 (z +0,8) | 0,968 → 0,970 (z +0,1) | 1,023 → 1,041 (z +0,6) |
| Sharpe Punkt 10/160 | 0,849 → 0,871 (z +2,0) | 0,951 → 0,972 (z +1,2) | 1,004 → 1,037 (z +1,3) |

- Etwa 0,5 Schein-Wechsel pro Jahr (15 seit 1997); an 2 % der Tage war dadurch eine andere Risiko-Allokation gehalten. In 6 von 8 betroffenen Jahren besser, in 2 schlechter.
- Die Rechnung oben (A′, andere Ersatzreihen, Kosten auch auf Schein-Wechsel) kam auf −0,011 / −0,005 / +0,006. Beide nicht signifikant: Die Änderung folgt der Logik (Sperre nur nach echtem Handel), nicht der Statistik.
- Live-Bot seit 06/2023: einziger Unterschied ist der 17.–29.12.2026 (gehalten bleibt 100 % XEON, die Sperre entfällt).

## 5. Überanpassung (frühere Tests, STUDIE.md)

| Test | Ergebnis |
|---|---|
| Permutationstest | p = 0,005 |
| Deflated Sharpe | ≈ 1 |
| Walk-forward | 0,67 gegen 0,68 |
| PBO (Proxys / ETFs) | 0,82–0,92 / 0,22–0,33 |
| White Reality Check | p 0,56–1,00 |

Lesart:

- Die Regelfamilie hat echten Gehalt (Permutation, Deflated Sharpe).
- Welche Parameter innerhalb des Plateaus gewinnen, ist dagegen Zufall (PBO, Reality Check).
- Das passt zum flachen Plateau: Feintuning bringt nichts. Deshalb gilt die Stabilitätsregel, Parameter nur bei signifikantem Vorteil zu ändern.
- Die Signifikanz 1997+ ist teilweise in-sample, weil die Regel auf ähnlichen Daten gewählt wurde.

## Fazit

Die Strategie steht auf einem soliden, mehrfach geprüften Fundament:

- Der Code ist korrekt.
- Die Regel ist robust.
- Die Geldmarkt-Wahl ist begründet.
- Über 30 Jahre liegt sie deutlich vor Buy & Hold, bei klar kleineren Verlusten.

Realistische Erwartung: 10–15 % p. a. vor Steuern, Sharpe 0,7–1,0, Maximalverlust 25–35 %. Die eigentliche Stellschraube in der Praxis sind die Handelskosten.

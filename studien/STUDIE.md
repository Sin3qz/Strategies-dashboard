# Studie 28.10.2026: Robustheit levGTAA, levTipsRegime, 1xGTAA

Alle Rechnungen nutzen den Code der Bot-Repos (Signale unverändert). Handel zum Schluss des Handelstags nach dem
Signal, 0,1 % Kosten je umgeschichtetem Euro, Cash ohne Zins. Synthetisch mit gehebelten Tagesrenditen der
Signalbasis (3x = 3 × Tagesrendite), daher ohne Produktgebühren und Swapkosten — für **Vergleiche zwischen Varianten**
gedacht, nicht als Prognose. Kein Anlageratschlag.

Zeitraum: Yahoo-Daten. TIP und IEF gibt es dort erst ab 2002/2003, EEMS ab 2011, Bitcoin ab 2014. Deine eigenen
Backtests ab 1987 reichen weiter; diese Studie ist eine unabhängige Gegenprobe der jüngeren Jahre.

Nachrechnen: Bot-Repos neben diesem Repo klonen (oder `BOT_REPO_DIR` setzen), dann z. B.
`python3 studien/levtips_robust.py`, `python3 studien/levgtaa_run.py`, `python3 studien/gtaa1x_run.py`.

## 1. levTipsRegime (ab 10/2004; Markt = 75 % 3x S&P 500 TR + 25 % BTC ab 2014, davor 100 % 3x S&P)

| Variante | CAGR | Max-DD | Sharpe |
|---|---|---|---|
| Neu: SMA280/220, IEF mit TLT/SMA200, Cooldown 10 | 41,1 % | −42,8 % | 1,23 |
| Alt ohne IEF | 38,0 % | −42,8 % | 1,18 |
| Ensemble (Mehrheit über S&P 240–320 / TIPS 180–260) | 41,3 % | −42,8 % | 1,23 |

- **IEF-Zweig:** in allen 400 SMA/Cooldown-Kombinationen höhere CAGR (Median +2,8 Pp), Max-DD unverändert.
  Aber: **seit 2019 in 81 % der Kombinationen schlechter** (Median −2,2 Pp; Zinswende 2022). Mit echten Produkten
  ab 12/2014 (Dashboard, EUR) etwa gleichauf (42,7 % neu vs. 43,5 % alt).
- **TLT-SMA-Länge** 125–250 fast egal (40,7–41,2 %): robust.
- **TIPS-SMA 220** sieht in Einzelwerten wie eine Spitze aus (200 und 240 je ~36 %), das Ensemble über 180–260 liefert
  aber dasselbe Ergebnis wie 220 → kein Zufallstreffer einer einzelnen Zahl.
- **Cooldown:** 10 ist das beste Verhältnis aus Rendite und Drawdown (5: mehr Wechsel, tieferer DD; 15/20: schlechter).

## 2. levGTAA (ab 06/2004)

| Parameter | Spanne getestet | CAGR-Spanne |
|---|---|---|
| Kurz-SMA K | 10–60 | 39,1–41,0 % |
| Lang-SMA-Bereich | 100–200 … 175–275 | 39,7–41,8 % |
| Vol-Target | aus, 40–85 % | 38,2–41,1 % |
| Ranglisten | 6 Sets | 39,5–42,2 % |
| Tilt Platz 1/2 | 30/70 … 60/40 | 38,4–42,7 % (60/40: Max-DD −50 %) |

Aktuell (SMA30, L 125–225, 1/3/6/9 + 3/6/12, 40/60, VT 55 %): **40,5 % CAGR, −44,5 % Max-DD, Sharpe 1,16**.
Sehr flache Hochebene → robust parametriert. **Größtes Risiko ist der Handelstag:** über alle 21 Monatstage
CAGR 34,8–42,1 % (Mittel 37,9 %), Max-DD bis −62 %. Der Monatsletzte liegt im oberen Bereich.

## 3. 1xGTAA (ab 2013; lange Historie ab 06/2008 mit EEM statt EEMS und EZU statt EMU Value vor deren Start)

Rhythmus (aktuelle Parameter): täglich mit Cooldown 10 = 13,4 % / −20,8 % / Sharpe 1,03; monatlich über alle
21 Tranchen Mittel 13,0 % (11,1–15,0 %), Sharpe 0,99 → **kein Vorteil für monatlich**, die Spanne ist Zufall des Tages.

Parameter (294 Kombinationen je Rhythmus): **Momentum 1/3/6/12 statt 1/3/6/9** ist durchgängig besser
(alle 49 SMA-Kombis Sharpe > 1; Ø CAGR 15,4 % statt 13,1 %; Ø Max-DD −15,5 % statt −20,6 %). SMA-Längen: Plateau
bei L 150–200, S 5–15.

| ab 06/2008 (täglich, Cooldown 10, SMA8/150, 40/60) | CAGR | Max-DD | Sharpe | Jahre besser |
|---|---|---|---|---|
| aktuell MoM 1/3/6/9 | 12,6 % | −20,8 % | 0,94 | – |
| **MoM 1/3/6/12** | **15,0 %** | **−17,1 %** | **1,10** | 13 von 19 |

Kostenstabil (0,05–0,40 % je Umschichtung: Vorsprung 2,3–2,8 Pp). Gewichte 50/50 oder levGTAA-Ensemble bringen
zusammen mit 1/3/6/12 nichts zusätzlich.

## Empfehlung

1. **levGTAA:** so lassen. Optional die Abhängigkeit vom Handelstag senken, indem du die Monatsumschichtung auf
   2–3 Handelstage verteilst (z. B. je ein Drittel am 1., 2. und 3. Handelstag).
2. **levTipsRegime:** SMA280/220/Cooldown 10 lassen. Der IEF-Zweig ist langfristig positiv und senkt kein Risiko;
   seit 2019 hat er geschadet. Wenn du ihn behältst: beobachten (Dashboard zeigt „alte Regel“ zum Vergleich).
3. **1xGTAA:** Momentum auf **1/3/6/12** umstellen, sonst alles lassen (täglich, Cooldown 10, SMA8/150, 40/60).
   Eine Zeile in `strategies/constants.py` (`lookbacks=(1,3,6,12)`); Warmup 252 Tage ist mit der Datenhistorie gedeckt.

## Nachtrag 28.10.2026 (Abend): Entscheidungen und Gegenproben

**levTipsRegime ohne Bitcoin (100 % 3x S&P 500 im Markt), Regel mit IEF (TLT/SMA200), Cooldown 10:**
synthetisch ab 10/2004 36,1 % CAGR / −49,2 % Max-DD / Sharpe 1,07 (alte Regel ohne IEF 33,2 %). IEF-Zweig in allen
100 SMA-Kombinationen vorn (Median +2,8 Pp), seit 2019 in 84 % hinten (Median −1,6 Pp). TLT-SMA 150/200/250:
35,7/36,1/36,1 % → SMA200 passt. Mit echten Produkten ab 12/2014 (Dashboard): 30,6 % / −52 % (mit 25 % Bitcoin waren es
42,7 % / −44 %).

**1xGTAA – ist 1/3/6/12 überangepasst?** (ab 07/2009, täglich, Cooldown 10, 16 SMA-Kombinationen S 5–15 / L 125–200)

| Momentum | CAGR (Median) | Max-DD | 2009–14 | 2015–20 | 2021–26 |
|---|---|---|---|---|---|
| 1/3/6/9 (alt) | 13,3 % | −20,8 % | 13,5 % | 9,7 % | 17,1 % |
| **1/3/6/12** | **14,9 %** | **−17,1 %** | 12,8 % | 10,9 % | 21,1 % |
| 1/3/6/9/12 | 14,1 % | −14,5 % | 14,3 % | 12,6 % | 15,4 % |
| Nachbarn 1/3/6/10, /11, /13 | 13,8 / 13,0 / 12,0 % | | | | |

- In allen 16 SMA-Kombinationen 2015–20 und 2021–26 vorn, 2009–14 in 15 von 16 leicht hinten.
- Die 4. Länge ist verrauscht (Nachbarn 11 und 13 schwächer) → realistisch eher +0,5 bis +1 Pp statt +1,6 Pp.
- 12 Monate ist die Standardlänge der Momentum-Literatur (Faber, Antonacci, Keller „13612“), nicht aus den Daten gesucht.
- Fazit: kein Hinweis auf grobe Überanpassung, der Vorsprung ist aber kleiner als die Tabelle zeigt. Umgestellt.

**1xGTAA-Cooldown** (1/3/6/12, Median über 16 SMA-Kombinationen): 0 Tage 10,8 %, 3: 13,1 %, 5: 14,6 %, 8: 13,8 %,
**10: 14,9 %**, 12: 12,9 %, 15: 14,7 %, 20: 12,6 % → Hochebene 5–15, 10 liegt in der Mitte → bleibt.

**1xGTAA-Produkte (in EUR, wöchentlich):**
- Rohstoffe: einen UCITS-ETF auf den DBC-Index (DBIQ Optimum Yield Diversified) gibt es nicht mehr (der Xtrackers DBLCI
  OY wurde 2021 auf Bloomberg ex-Agriculture umgestellt). Ab 02/2017 gegen DBC: Invesco Bloomberg (CMOD) 7,0 % p. a.
  (Korr. 0,90), **WisdomTree Enhanced Commodity USD Acc (IE00BYMLZY74, Xetra WTIC; TER 0,23 %, 428 Mio. €)** 8,3 %
  (Korr. 0,90), DBC 9,6 %. WisdomTree rollt ähnlich optimiert wie DBC → neues Produkt.
- Cash: BIL in EUR gegen Xeon (EUR-Geldmarkt) Korrelation 0,07, Jahresabweichung bis ±13 Pp (Dollarkurs). **Xtrackers II
  USD Overnight Rate Swap 1C (LU0321465469, Xetra XFFE; TER 0,10 %, 357 Mio. €)** seit 2015 je Jahr ≤ 1 Pp neben BIL →
  neues Produkt (bildet das Signal ab; trägt wie die übrigen 1xGTAA-ETFs das Dollar-Risiko).
- Mit Produkten ab 08/2022 (Dashboard): 18,0 % CAGR / −10,1 % Max-DD (vorher 13,3 % / −13 %).

**levGTAA – täglich mit Cooldown statt monatlich?** (synthetisch ab 06/2004, gleicher Kern, Vol-Target 55 %; umschichten,
wenn sich die Bausteine ändern oder der Umschlag eine Schwelle übersteigt, danach Sperre)

| Variante | CAGR | Max-DD | Umschichtungen/Jahr |
|---|---|---|---|
| **monatlich (aktuell)** | **40,5 %** | **−44,5 %** | 12 |
| täglich, Cooldown 10, nur bei Baustein-Wechsel | 41,2 % | −46,9 % | 9 |
| täglich, Cooldown 10, Schwelle 10 % / 20 % / 30 % | 37,5 / 40,7 / 40,9 % | −46,9 % | 10–14 |
| täglich, Cooldown 5 (alle Schwellen) | 36,0–39,0 % | −45 bis −47 % | 13–22 |
| täglich, Cooldown 15 / 21 (alle Schwellen) | 37,6–38,9 % / 34,8–40,0 % | bis −58 % | 7–11 |

Nur eine von 16 Varianten ist knapp besser (+0,7 Pp bei tieferem Drawdown), die meisten schlechter → monatlich bleibt.
Grund: levGTAA mittelt über 202 Teilentscheidungen und skaliert per Vol-Target; die Zielquoten ändern sich fast täglich ein
wenig, ein „Wechsel“ ist nicht klar definiert und das Ergebnis hängt an willkürlichen Schwellen. 1xGTAA dagegen kennt nur
„Baustein qualifiziert ja/nein“ (Top-2, 40/60) – ein Wechsel ist eindeutig, die tägliche Prüfung reagiert früher und es
entfällt das Glück des Handelstags (monatliche Tranchen 11,1–15,0 %).

**1xGTAA – SMA-Längen (Momentum 1/3/6/12, täglich, Cooldown 10, ab 07/2009, 56 Kombinationen; lange Historie mit EEM vor
EEMS und EZU vor EMU Value)**

CAGR in % (Zeile = kurze SMA S, Spalte = lange SMA L):

| S \ L | 100 | 125 | 150 | 175 | 200 | 225 | 250 |
|---|---|---|---|---|---|---|---|
| 1 | 11,6 | 12,2 | 13,8 | 14,1 | 14,5 | 14,5 | 14,8 |
| 3 | 11,9 | 13,7 | 13,4 | 14,6 | 15,2 | 14,4 | 14,5 |
| 5 | 11,3 | 14,0 | 14,5 | 15,1 | 14,7 | 14,4 | 14,4 |
| **8** | 11,8 | 14,0 | **15,1** | 15,3 | 15,1 | 14,9 | 14,4 |
| 10 | 12,5 | 13,9 | 15,2 | 15,5 | 15,0 | 14,6 | 14,4 |
| 15 | 13,3 | 13,9 | 14,7 | 15,1 | 14,3 | 14,4 | 14,1 |
| 20 | 12,9 | 13,2 | 14,6 | 14,7 | 14,1 | 13,8 | 13,8 |
| 30 | 12,0 | 13,2 | 13,7 | 14,0 | 14,0 | 13,8 | 13,2 |

- SMA8/150: 15,1 % CAGR, −17,1 % Max-DD, Sharpe 1,12 (Platz 8 von 56 nach CAGR, Platz 6 nach Sharpe).
- Hochebene S 5–15 / L 150–200: 14,3–15,5 % CAGR, Sharpe 1,07–1,14 → 8/150 liegt mitten drin, kein Ausreißer.
- Nur L = 100 (11–13 %) und S = 30 fallen klar ab.
- Out-of-Sample: Das beste Paar auf 2009–2017 (10/175, 11,9 %) brachte 2018–2026 18,9 %; 8/150 brachte 18,4 %
  (Median aller Paare 17,8 %). Rangkorrelation In- zu Out-of-Sample 0,59 → die Hochebene ist stabil, die Wahl innerhalb
  der Hochebene ist Rauschen. **Ergebnis: SMA8/150 beibehalten.**

**1xGTAA – zusätzliches Rebalancing auf 40/60, solange die Position gleich bleibt?** (ab 07/2009, 1/3/6/12, Cooldown 10,
0,1 % Kosten; Median über 16 SMA-Kombinationen, dazu SMA8/150)

| Variante | CAGR 8/150 | Max-DD 8/150 | Umschichtungen/Jahr | Median CAGR (16 SMA) |
|---|---|---|---|---|
| **keins (Bot heute)** | **15,1 %** | **−17,1 %** | 16,9 | 14,9 % |
| alle 21 Handelstage nach dem Kauf | 15,0 % | −17,1 % | 20,1 | 14,8 % |
| alle 42 / 63 / 126 Tage | 15,0 / 15,1 / 15,1 % | −17,1 % | 17,5 / 17,1 / 16,9 | 14,8–14,9 % |
| am Monatsende | 15,1 % | −16,9 % | 28,9 | 14,9 % |
| bei Drift > 5 / 10 / 15 Pp | 15,1 % | −17,1 % | 16,9 | 14,9 % |
| Kontrolle: Drift > 0,5 / 1 / 2 Pp | 15,05 / 15,05 / 15,08 % | −17,0 bis −17,3 % | 54,9 / 28,4 / 19,3 | – |

- Kein Unterschied über 0,1 Pp. Grund: Positionen werden kurz gehalten (Median 11 Handelstage, nur 14 % länger als
  21 Tage, 1 % länger als 63 Tage), und 107 von 293 Umschichtungen sind bereits ein Tausch von Platz 1 und 2 (40/60 → 60/40),
  also ein Rebalancing. Die Gewichte driften deshalb kaum.
- **Ergebnis: kein zusätzliches Rebalancing.** Es kostet nur zusätzliche Orders.

## Nachtrag 29.10.2026: Gewichtung 1xGTAA, SMA 8/175, levGTAA-Parameter, Cash-Puffer

**1xGTAA 50/50 statt 40/60** (2009-07 bis 2026-10, SMA8/150, 1/3/6/12, Cooldown 10, nicht besetzter Platz verzinst mit BIL):

| Gewichtung | CAGR | MaxDD | Sharpe | Trades p. a. | Umschlag p. a. | 2009–14 | 2015–20 | 2021–26 |
|---|---|---|---|---|---|---|---|---|
| 40/60 (aktuell) | 15,1 % | −17,1 % | 1,12 | 16,9 | 13,7× | 12,9 % | 10,9 % | 21,8 % |
| 50/50 | 14,3 % | −16,3 % | 1,06 | 12,6 | 11,0× | 12,7 % | 9,8 % | 20,7 % |
| 60/40 | 15,3 % | −17,7 % | 1,08 | 16,9 | 10,7× | 13,0 % | 10,6 % | 22,8 % |

50/50 spart rund ein Viertel der Trades (Platztausch 1↔2 löst keinen Handel aus), ist aber in allen drei Teilzeiträumen,
in allen 16 SMA-Kombinationen (S 5–15, L 125–200; Sharpe 50/50 stets 0,04–0,07 niedriger) und auch bei 0,2 % Kosten
(13,1 % vs. 13,6 %) schwächer. **Entscheidung: 40/60 bleibt.**

**1xGTAA SMA8/175 statt 8/150** (feines Gitter S 5–15 × L 140–200): Plateau 14,4–15,5 % CAGR überall. 8/175: 15,3 % /
−19,2 % / Sharpe 1,13; 8/150: 15,1 % / −17,1 % / 1,12. Ab L 175 springt der MaxDD bei kurzer SMA (S ≤ 8) auf −19 bis −23 %,
unter L 150 sinkt die CAGR. Die Mitte zwischen beiden Kanten liegt bei L 150–160, nicht bei 175. Unterschiede in der CAGR
(±0,3 Pp) liegen weit unter dem Standardfehler (~3 Pp über 17 Jahre). **Entscheidung: 8/150 bleibt.**

**levGTAA Momentum-Ranglisten × SMA-Längen × kurze SMA** (72 Varianten, 2004–2026, Bot-Kern momentum_core, Vol-Target 55 %):
alle Varianten 39,7–43,8 % CAGR, MaxDD −39 bis −48 %, Sharpe 1,15–1,22. Aktuell (1/3/6/9 + 3/6/12, L 125–225, SMA30):
40,5 % / −44,5 % / 1,16. Nur 1/3/6/12 läge im Mittel bei 42,8 %, war aber 2004–2014 nicht besser (Sharpe 0,98 vs. 1,00);
die bessere Variante in-sample (1/3/6/9, L 100–200, SMA40: 33,1 % in-sample) lag out-of-sample (2015–2026) unter dem
Median (48,3 % vs. 53,3 %). Rangkorrelation in-sample/out-of-sample: **−0,55** – wer nach der Vergangenheit das Beste
auswählt, liegt danach eher schlechter. **Entscheidung: levGTAA bleibt unverändert** (breites Ensemble, kein Datamining).

**Cash-Puffer für wikifolio-Gebühren** (tägliche Produkt-Equity 12/2014–10/2026, Gebühren wie bei wikifolio aus dem Cash:
0,95 % p. a. täglich, 5 % auf jedes neue Hoch über der HWM). wikifolio-Regeln (Hilfecenter): negatives Cash muss bei
investierbaren wikifolios binnen 7 Tagen ausgeglichen werden, **während der Emission darf es nicht negativ werden**.
Anteil der Zeiträume, in denen das Cash vor dem nächsten Auffüllen unter 0 fällt / mittlerer Puffer:

| | Auffüllen | fest 0,5 % | fest 1 % | bisher (Monatsende q90) | neu q90 Monatshoch | neu q95 Monatshoch |
|---|---|---|---|---|---|---|
| levGTAA | monatliche Umschichtung | 17,6 % / 0,50 % | 6,3 % / 1,00 % | 9,2 % / 0,43 % | 8,5 % / 0,51 % | 7,0 % / 0,63 % |
| levTipsRegime | nur bei Signalwechsel | 16,9 % | 7,0 % | 21,1 % | 16,9 % | 15,5 % (bis −3,8 %) |
| levTipsRegime | Wechsel + monatlicher Cash-Check | 5,7 % | 0,5 % | 3,8 % | 2,4 % / 0,43 % | 1,4 % / 0,54 % |

Regel im Rechner: Puffer = 0,08 % Monatsgebühr + 5 % × (höchster Stand in 21 Handelstagen − nötiger Anstieg bis zur HWM)
+ 0,05 %, aufgerundet auf 0,05 %, höchstens 1 %. Höchster Stand = 95-%-Wert während der Emission, sonst 90-%-Wert
(levGTAA 26,7 % / 20,6 %, levTipsRegime 17,7 % / 14,3 %). Bei levTipsRegime (täglich mit Cooldown, Wechsel selten) ist der
monatliche Cash-Check nötig: ohne ihn läuft das Cash in 15–21 % der Zeiträume leer. Der Puffer kostet im Mittel
0,1–0,3 Pp Rendite im Jahr.

## Nachtrag 29.10.2026 (2): 1xGTAA täglich vs. monatlich (Kosten) und Overfitting-Test SMA8/150

**Kosten und Umschlag** (2009-07 bis 2026-10, SMA8/150, 1/3/6/12, 40/60; Umschlag = umgeschichteter Anteil pro Jahr):

| Variante | Trades p. a. | Umschlag p. a. | Kosten p. a. bei 0,1 % | CAGR brutto | 0,1 % | 0,2 % | 0,3 % | 0,5 % | MaxDD | Sharpe |
|---|---|---|---|---|---|---|---|---|---|---|
| täglich, Cooldown 10 (aktuell) | 16,9 | 13,7× | 1,37 % | 16,6 % | 15,1 % | 13,6 % | 12,2 % | 9,3 % | −17,1 % | 1,12 |
| täglich, Cooldown 5 | 24,2 | 19,4× | 1,94 % | 16,6 % | 14,5 % | 12,5 % | 10,5 % | 6,6 % | −15,3 % | 1,08 |
| täglich, Cooldown 15 | 13,0 | 10,8× | 1,08 % | 17,0 % | 15,8 % | 14,7 % | 13,5 % | 11,2 % | −13,0 % | 1,16 |
| monatlich (Monatsletzter) | 12,7 | 7,4× | 0,74 % | 14,2 % | 13,4 % | 12,7 % | 11,9 % | 10,3 % | −20,5 % | 0,99 |
| monatlich (1. Handelstag) | 12,5 | 7,2× | 0,72 % | 13,5 % | 12,7 % | 12,0 % | 11,2 % | 9,7 % | −25,7 % | 0,93 |

Täglich mit Cooldown kostet knapp doppelt so viel, bringt brutto aber 2,4 Pp mehr. Der Vorsprung hält bis etwa
0,35 % Kosten je umgeschichtetem Euro (ETF-Spreads im wikifolio typischerweise 0,05–0,2 %). Cooldown 15 läge vorn,
war aber 2021–2026 schwächer (17,4 % vs. 21,8 %); 10 bleibt als Mitte des Plateaus 5–15.

**Overfitting SMA8/150:**
- CSCV (Bailey/López de Prado): 56 SMA-Paare (S 1–30 × L 100–250), 16 Zeitblöcke, alle 12.870 Aufteilungen in
  8 in-sample / 8 out-of-sample. **PBO 28 %** (Anteil, in dem das in-sample beste Paar out-of-sample unter dem Median liegt;
  50 % hieße: Auswahl wertlos). Sharpe des in-sample Besten fällt von 1,16 auf 1,09 (normaler Auswahl-Abschlag).
- **SMA8/150 liegt out-of-sample in 96 % der Aufteilungen über dem Median** (Median-Perzentil 88 %); über alles Rang 6
  von 56 (Sharpe 1,12; bestes Paar 10/175 mit 1,14; Median 1,06).
- Walk-forward: jedes Jahr das in den 5 Vorjahren beste Paar nehmen (ohne Blick in die Zukunft) ergibt 2015–2026 CAGR
  15,8 % / Sharpe 1,21; fest 8/150 16,2 % / 1,24.
- Fazit: 8/150 ist kein Zufallstreffer auf einer Spitze, sondern liegt in einem breiten, stabilen Bereich; eine
  „optimierte“ Auswahl bringt nichts. **Bleibt.**

## Nachtrag 29.10.2026 (3): Aus welcher Position Cash holen?

Frage: Beim Auffüllen des Cash (Gebühren) die Position verkaufen, die gegenüber der **gehaltenen** Allokation oder gegenüber
dem **heute simulierten** Signal übergewichtet ist? Ziel: kein Verkauf, der beim nächsten Monatssignal zurückgekauft wird.

levGTAA, Bot-Kern, 267 Monatsentscheidungen 2004–2026; Abstand = Umschlag zwischen Allokation und tatsächlicher Entscheidung:

| Tage vor Monatssignal | Ø Abstand simuliert → Entscheidung | Ø Abstand gehalten → Entscheidung | stärkste Reduktion richtig vorhergesagt |
|---|---|---|---|
| 1 | 3,9 % | 16,3 % | 93 % |
| 3 | 6,6 % | 16,3 % | 90 % |
| 5 | 7,5 % | 16,3 % | 86 % |
| 10 | 11,3 % | 16,3 % | 78 % |
| 15 | 14,3 % | 16,3 % | 69 % |
| 20 | 16,1 % | 16,3 % | 61 % |

**Entscheidung (im Rechner, Ziel „Nur Cash auf Soll bringen“):** levGTAA in den letzten 10 Handelstagen vor dem
Monatssignal Referenz = heute simuliertes Signal, sonst gehaltene Allokation. levTipsRegime (täglich, Cooldown): gehaltene
Position, außer das Tagessignal weicht ab (Wechsel steht an). 1xGTAA (täglich, Cooldown 10, kein wikifolio): gleiche Regel
wie levTipsRegime. Verkauft wird die Position, die gegenüber der Referenz am stärksten übergewichtet ist.

## Nachtrag 30.10.2026: levGTAA – Teilpositionen mit 1x statt 3x + Cash („Hebel-Optimierung“)?

Frage: Hält levGTAA nur einen Teil in 3x-Produkten und den Rest in Cash/Geldmarkt, ließe sich dasselbe Exposure mit mehr
1x-ETF und weniger Cash darstellen (z. B. 33 % 3x + 67 % Cash ≈ 100 % 1x). Lohnt sich das – auch nach Turnover, Zinsen
auf das Cash und Pfadabhängigkeit der täglich gehebelten Produkte?

Methode: gleiche Monatsentscheidungen wie der Bot (Quoten nach Vol-Target, 278 Monate 09/2003–10/2026), Handel am
1. Handelstag zum Schluss, tägliche Rechnung je Produkt (Bitcoin bleibt 1x).
- 3x-Produkt täglich: 3 × Index − 2 × Fed Funds − Kosten (die Pfadabhängigkeit des täglichen Resets ist damit voll drin);
  1x-UCITS-ETF mit TER (NDX 0,30 %, UST 7-10y 0,07 %, Gold-ETC 0,12 %), im Monat gehalten (läuft mit den Kursen).
- Cash/Geldmarkt mit Zinsen: USD Fed Funds − 0,10 %; EUR echte XEON-Renditen (vor 2008 EZB-Einlagensatz − 0,10 %).
- Kosten der 3x-Produkte in drei Stufen: nur TER (QQQ3 0,75 %), TER + 0,5 % auf den 2x-Kredit, TER + 1,25 % auf den
  2x-Kredit (= 3,25 % p. a.; so viel verlor QQQ3 2012–2026 tatsächlich gegenüber 3 × Index − 2 × Fed Funds, also etwa
  0,01 % pro Tag zusätzlich zur TER). Die Yahoo-Reihe von 3TYL ist fehlerhaft (Sprünge, 178 Tage ohne Kurs) und wurde
  nicht zur Kalibrierung genutzt.
- Spreads je gehandeltem Euro: 3x 0,10 %, 1x 0,05 %, Bitcoin 0,10 %; zusätzlich ×3 als Härtetest.
- Varianten: Bot (3x + Cash); Mix (so viel 1x wie das Kapital ohne Bitcoin zulässt, Rest 3x, kein Cash nötig);
  „ganz oder gar nicht“ (nur wenn alles in 1x passt).

Ergebnis (Mix − Bot, CAGR p. a.):

| | 3x-Kosten nur TER | TER + 0,5 % | TER + 1,25 % (≈ QQQ3 real) |
|---|---|---|---|
| USD 2003–2026 | +0,04 % | +0,09 % | +0,17 % |
| EUR 2004–2026 | +0,68 % | +0,73 % | +0,81 % |
| EUR ohne Wechselkurseffekt | | +0,21 % | |
| USD, Spreads ×3 | −0,17 % | | ±0,00 % |

- Der Mix greift in 102 von 278 Monaten (37 %), ganz 1x nur in 6; im Schnitt werden nur 11 % des 3x-Exposures in 1x
  umgelegt, weil levGTAA meist voll investiert ist (Ø Exposure der 3x-Bausteine 2,2). Turnover steigt von 260 % auf
  313 % p. a. (Wechsel zwischen 1x- und 3x-Produkt von Monat zu Monat).
- Reiner Pfadeffekt (ohne alle Kosten, Cash = Finanzierung): +0,14 % p. a. für den Mix.
- Zinsen auf Cash: Das 3x-Produkt zahlt intern Zinsen auf 2 × das eingesetzte Kapital; das Cash daneben verdient
  ungefähr dieselben Zinsen. Deshalb bringen „mehr Cash-Zinsen beim 3x“ bzw. „weniger Cash beim 1x“ netto fast nichts –
  übrig bleiben nur die Kostendifferenz der Produkte und der Pfadeffekt.
- Der größere Vorsprung in EUR stammt fast ganz aus dem Wechselkurs (mehr USD-Vermögen im Mix) und konzentriert sich auf
  Krisenjahre mit starkem Dollar (2008 +5,1, 2009 +3,8, 2022 +2,4, 2018 +1,6 Prozentpunkte); 2020 und 2025 kostete er.
  Das ist Währungsrisiko, kein verlässlicher Vorteil. MaxDD und Vola praktisch gleich (−46,3 % vs. −46,6 %).
- Teilzeiträume (USD, 3x-Kosten real): 2004–2014 +0,20 %, 2015–2026 +0,24 %, 2009–2021 +0,17 %, 2022–2026 +0,24 % p. a.

**Entscheidung: bleibt bei 3x + Cash/Geldmarkt.** Der strukturelle Vorteil des Mix liegt bei 0,1–0,2 % p. a. (bei
einer CAGR um 35 %), verschwindet schon bei höheren Spreads und kostet 20 % mehr Umschlag, doppelte Orders (1x und 3x je
Baustein, monatlich wechselnd) und mehr USD-Währungsrisiko. Der einzige größere Effekt (EUR) ist Wechselkurs-Glück in
Krisen, nicht Hebel-Optimierung. „Ganz oder gar nicht“ betrifft nur 6 Monate und bringt +0,02–0,05 % – ebenfalls nicht
lohnend.

## Nachtrag 31.10.2026: Wochenendkurse (Bitcoin) – Freitagsschluss oder jüngster Kurs vor dem Handel?

Prüfung aller Signal-Ticker der vier Bots (Yahoo, volle Historie): nur **BTC-USD** hat Wochenendkurse (1.265 Tage seit
2014); ^NDX, TLT, GC=F, QQQ, IEF, GLD, ^SP500TR, TIP, EEMS, AW1T.DE, EURUSD=X, DBC, BIL, EEM, ^BSESN haben keine. Die Bots
rechnen auf dem NYSE-Kalender und verwerfen Wochenendwerte (`common.oncal`); das Monatssignal steht damit mit dem
Schluss des letzten Handelstags fest (Bitcoin: Yahoo-Tagesschluss in UTC desselben Tages) und ändert sich bis zum Handel
nicht mehr. Ein SMA ist der Mittelwert der letzten N Handelstags-Schlusskurse; ohne neuen Handelstag ändert er sich nicht.

Backtest levGTAA (Bot-Kern, 278 Monatsentscheidungen, Bitcoin ab 10/2014): Bitcoin in der Entscheidung durch den jüngsten
Tagesschluss vor dem Handelstag ersetzen (z. B. Sonntag statt Freitag; jede Entscheidung einzeln, übrige Historie
unverändert). 70 Monatsenden lagen vor einer Lücke, nur in **5** ändern sich die Quoten (je ≤ 10 %). Ergebnis (USD und EUR,
Produkte und Kosten wie in der Hebel-Studie): CAGR −0,20 % p. a., MaxDD gleich, P(besser) 28 % – kein Vorteil, eher Rauschen.
**Entscheidung: bleibt beim Schlusskurs des letzten Handelstags** (wie im Backtest, für alle Bausteine gleich; das Signal
steht Freitagabend fest).

**Nachtrag 31.10.2026 (Entscheidung geändert):** Auf Wunsch zählt die jüngste Information – levGTAA nimmt für Bitcoin
ab sofort den jüngsten **abgeschlossenen** Tagesschluss (UTC) vor dem Handelstag (z. B. Sonntag bei Handel am Montag).
Umsetzung im Bot (levgtaa-signalbot, `btc_for_trade`/`btc_override`): nur der Bitcoin-Wert der Entscheidungszeile wird
ersetzt, SMA-Längen und Momentum-Fenster bleiben auf NYSE-Handelstagen; bis der Tagesschluss vorliegt, ist das Signal
vorläufig und es geht keine ntfy raus. Wirkung im Backtest wie oben (5 von 70 Entscheidungen, −0,2 % p. a., nicht
signifikant); zwei geänderte Entscheidungen (2020-07, 2025-02) unabhängig nachgerechnet – identisch.

## Nachtrag 01.–03.11.2026: QQQ vs. ^NDX, Handels- vs. Kalendertage, 1xGTAA-Nachrücken, MR-Anleihe, Rohstoff-ETF

**levGTAA-Signal QQQ statt ^NDX** (Bot-Kern, 279 Monatsentscheidungen ab 2003, vereinfachte Rechnung ohne Kosten):
14 Entscheidungen anders (3 um > 10 %), CAGR 40,33 % vs. 40,27 %, MaxDD und Sortino gleich. Dividenden-Stresstest
(Rendite +1 % bzw. +3 % p. a., Signal mit/ohne Dividende): Vorzeichen wechselt (+0,37 / −0,93 % p. a.) – Rauschen.
QQQ: Historie erst ab 1999, Schlusskurs-Abweichung zum Index bis 2004, Fondsgebühr, mögliche Fehler in Yahoos
Dividendenbereinigung. **Entscheidung: ^NDX bleibt.** Neu prüfen, falls die Nasdaq-Dividende deutlich über 2 % steigt.

**SMA auf Handels- oder Kalendertagen** (levGTAA, Kalendertage = Wochenenden mit letztem Kurs aufgefüllt, Bitcoin
mit echten Wochenendkursen): gleichwertige Längen (×1,45) CAGR 38,4 % vs. 40,3 %, gleiche Zahlen 37,6 %. Raster aus
9 Kombinationen (SMA15/30/45 × Band 75–175/125–225/175–275): Handelstage in 8 von 9 besser (Sortino), Ø +1,2 % CAGR.
Grund: Auffüllen gewichtet Freitagskurse dreifach (künstlicher Wochenrhythmus), Fensterlänge schwankt mit Feiertagen.
**Entscheidung: Handelstage für alle Strategien.**

**1xGTAA – Nachrücken statt Cash** (nicht qualifizierter Top-2-Platz → nächster qualifizierter Platz 3/4), Bot-Regel,
07/2009–10/2026, 0,1 % Kosten, freies Kapital in BIL:

| Variante | CAGR | MaxDD | Sharpe | Sortino |
|---|---|---|---|---|
| Bot (Platz 1/2, sonst Cash) | 15,1 % | −17,1 % | 1,12 | 1,39 |
| Nachrücken bis Platz 3 | 13,8 % | −28,8 % | 1,02 | 1,27 |
| Nachrücken bis Platz 4 / unbegrenzt | 13,4 % | −28,8 % | 0,99 | 1,25 |

Bootstrap (63-Tage-Blöcke, 2.000×): Nachrücken in 0 % besser; SMA-Gitter 16 Kombinationen: nur 2 besser.
**Entscheidung: kein Nachrücken.**

**MR-Rebound – Anleihe-Produkt** (Signal TLT unverändert; synthetisch ab 2004 aus 1x-ETFs: L·r − (L−1)·Geldmarkt − TER,
übrige Bausteine 3x QQQ/EEM/Sensex in USD, echte Bot-Entscheidungen):

| Anleihe | CAGR | MaxDD | Sharpe | 2022–2026 |
|---|---|---|---|---|
| 5x TLT (TER 3,75 %) | 17,8 % | −44,3 % | 0,71 | −2,7 % p. a. |
| **3x IEF (TER 0,30 %)** | **17,8 %** | **−38,6 %** | **0,84** | **+6,5 % p. a.** |
| 1x TLT (TER 0,07 %) | 17,5 % | −39,0 % | 0,83 | +7,4 % p. a. |

Mit echten Produkten ab 05/2023 (Dashboard): 3x IEF CAGR +7,7 %, MaxDD −26 % (5x TLT: −4,8 %, −40 %).
**Entscheidung: 3x IEF ab 02.11.2026** (gleiches Produkt wie levGTAA).

**1xGTAA – Rohstoff-ETF UBS CMCI ex-Agriculture (IE00BZ2GV965, TER 0,34 %) statt WisdomTree Enhanced Commodity
(IE00BYMLZY74, TER 0,23 %)**, 06/2017–10/2026, Bot-Regel; UBS-Kurse aus CXAU.L (USD; CXAP.L hat fehlerhafte Tage):

| Rohstoff-Baustein | CAGR | MaxDD | Sharpe | Sortino |
|---|---|---|---|---|
| **heute: Signal DBC, Invest WisdomTree** | **16,9 %** | −14,9 % | **1,28** | **1,60** |
| Signal + Invest UBS (wie Kollege) | 16,1 % | −14,9 % | 1,21 | 1,46 |
| Signal DBC, Invest UBS | 16,6 % | −15,5 % | 1,24 | 1,54 |
| Signal + Invest WisdomTree | 17,0 % | −14,9 % | 1,28 | 1,56 |

Buy & Hold ab 06/2016: UBS 11,1 % p. a. (Vola 16,2 %, MaxDD −35,9 %), WisdomTree 8,6 % (13,4 %, −27,6 %), DBC 9,9 %.
Der UBS-ETF lief allein besser (mehr Energie/Metalle, keine Agrar), in der Strategie aber nicht: Rohstoffe sind im
Mittel nur zu 12 % gehalten, und dann zählt das Timing, nicht die Dauerrendite. **Entscheidung: WisdomTree bleibt.**

## Nachtrag 22.11.2026: Langzeit-Backtests ab 1987/1995 und neutrale Parameterprüfung (alle vier Strategien)

Skripte und Ergebnistabellen: `studien/lang1987/`. Regeln: unveränderte Bot-Kerne (`momentum_core`, `dip_core`, `gtaa_botcore`,
levTips `target_series`/`machine` wörtlich, Identität geprüft). USD, 0,1 % Kosten je umgeschichtetem Betrag, Cash mit T-Bill,
Hebelprodukte = echte Produkte ab Start (3TYL erst ab 05/2018, Yahoo vorher fehlerhaft), davor Hebel × Basis − (Hebel−1) × T-Bill
− am echten Produkt kalibrierte Restkosten (3x Nasdaq 1,65 %, 3x IEF 0,86 %, 3x Gold 4,22 %, 3x S&P 3,07 %, 3x EM 2,8 %, 3x India 6,6 % p. a.).

**Daten (echte Reihe ab Verfügbarkeit, Ersatz nur davor; Wochen-Korrelation bzw. Signal-Übereinstimmung mit dem Original):**
TLT ← VUSTX (0,99) · GC=F ← Bank-of-England-Goldpreis XUDLGPD 1979–2017 (0,94; Bundesbank-Fixing als Gegenprobe) · QQQ ← ^NDX + 0,56 % Dividende ·
IEF ← Nachbau aus ^TNX, Duration 7,5 (0,98; VFITX nur 0,96 bei Beta 1,35) · S&P 500 TR ← ^GSPC + 3 % · TIPS: TIP ← VIPSX (Signal 98 %) ←
Fed-TIPS-Kurve 1999 (83 %) ← ^TNX − Cleveland-Fed-Inflationserwartung (80 %, entspricht etwa einer Nominalanleihe) · EEM ← VEIEX (0,97) ·
EZU ← VEURX (0,97) statt EMU Value (EZU ↔ EMU Value 87 %) · DBC ← S&P GSCI (0,95) · EEM statt EM Small Caps (88 %).

**Verfahren (ohne Vorrang für die aktuellen Parameter):** monatliche Strategien an allen 21 Entscheidungstagen gerechnet und gemittelt
(Tranchen-Portfolio; der Monatsletzte war bei allen zufällig ein guter Tag), Kennzahlen inkl. Minimax3/Minimax5 (schlechtester von 3/5
Teilzeiträumen), Plateau-Mitte über die mit den Gitter-Nachbarn geglättete Sharpe, Block-Bootstrap aktuell vs. neutrale Plateau-Wahl,
PBO (CSCV, 16 Blöcke), bei levGTAA zusätzlich Deflated Sharpe, White-/Hansen-Bootstrap (431 Alternativen), Walk-forward.

| Strategie (Zeitraum) | aktuell | Ergebnis | Entscheidung |
|---|---|---|---|
| levGTAA (1987–2026) | 1/3/6/9 + 3/6/12, SMA 30 vs. 125–225, VT 55 %, Tilt 40/60: Sharpe 0,78, CAGR Ø 21 Tage 25,3 % | Rang 75/433; Plateau-Wahl (3/6/12, SMA 50, 200–250) +1,7 Pkt nicht signifikant (KI −0,8…+4,1); PBO 74 %; SPA p = 0,95; Walk-forward schlechter; frühere Parameter (1/3/6/9, SMA 8/150) signifikant schlechter (−1,0…−5,7 Pkt, P = 0,01) | unverändert |
| levTipsRegime (1987–2026; 2001–2026 echte TIPS) | S&P 280 / TIPS 220 / TLT 200 / Cooldown 10: 24,5 % / −58,7 % / 0,72 (2001+: 25,4 % / 0,83) | S&P-Plateau 200–340 (≤180: MaxDD −80 %), TIPS 160–220 gezackt, ab 230 schwächer, TLT egal, Cooldown 5–15; Plateau-Wahl ±4 Pkt nicht signifikant; Ensemble-Variante gleiche Sharpe, 3–4 Pkt weniger MaxDD; PBO 45 % | unverändert (Ensemble optional) |
| MR-Rebound (1995–2026) | S 75–125, L 175–250, Rebound 42/50/56, Gate 100/200/250, Tilt 1/3–2/3: 20,1 % / −40,9 % / 0,79 | in S, L und Gate jeweils bester Ø-Wert, Rebound flach; roher Rang 3/625 (damals auf diesen Daten gewählt), geglättet Rang 76 (0,80 vs. max. 0,81); PBO 99 % | unverändert |
| 1xGTAA (1995–2026, breite Indizes) | SMA 8/150, 1/3/6/12, Cooldown 10, 40/60: 13,9 % / −22,8 % / 0,79 | SMA kurz 8–20 flach, lang 150–200 gut (175 Mitte, +0,5 Pkt n. s.), Cooldown 10 bester Wert; 3/6/12 nur im Gesamtmittel vorn, bei Cooldown 10 in 50 % der Kombinationen, ab 2006 schlechter; PBO 60 % | unverändert (L 175 gleichwertig) |

Folgerung: Alle vier Strategien liegen auf breiten Plateaus; keine Alternative ist signifikant besser, Optimieren zwischen den Varianten ist
überwiegend Rauschen (PBO 45–99 %). Die realistische Erwartung liegt bei den Mittelwerten über die Entscheidungstage, nicht beim Monatsletzten
(levGTAA ~25 %, MR ~18 %). Grenzen: vor den Produkt- und ETF-Starts Nachbildungen; das TIPS-Signal vor 1999 trägt kaum TIPS-eigene Information.

### Finale Parameter (Entscheidung 28.11.2026)

**Was die Prüfungen gezeigt haben**
1. *Ränge innerhalb der Plateaus sagen nichts voraus* (`verify_oos.py`, `unbiased.py`): Auswahl auf einem Teil der Historie, Bewertung
   auf dem Rest (Hälften, Drittel). Die gewählte Variante landet im Testzeitraum im Schnitt auf Perzentil 3–51, meist unter dem Zufall.
2. *Das Zickzack über die SMA-Länge ist Rauschen* (`tips_zz.py`, `zz.py`): Die Abweichungen vom geglätteten Verlauf korrelieren zwischen
   unabhängigen Zeiträumen mit +0,12 / +0,02 / −0,12 / +0,18 (≈ 0). Beispiel TIPS 200: Die „Delle“ fehlt 1987–2006 ganz (±0,000) und
   stammt zu 40 % aus einer einzigen 11-Tage-Episode im März/April 2026. Ein Punktvergleich mit P-Wert ist bei vielen eng verwandten
   Varianten irreführend (Mehrfachtests) – bewertet wird deshalb nur der geglättete Verlauf.
3. *Das Optimum wandert mit den Marktphasen* (z. B. levTips S&P: 1987–2000 lang, 2000–2013 mittel, 2013–2026 kurz; TIPS: 1987–2000 und
   2009–2017 ≈ 200, 2018–2026 ≈ 150). Ein Bestwert für alle Phasen existiert nicht.
4. *Ersatzindizes können die Wahl verfälschen*: 1xGTAA auf MSCI EMU/EM spricht für 1/3/6/9, auf den echten Bot-Assets 2012–2026
   (EM Small Caps, EMU Value) ist 1/3/6/12 in 94 % der Paare besser (`gtaa1x_real.py`).

**Entscheidungsregel (für alle Strategien gleich, ohne Vorrang für bisherige Werte)**
(a) Nur geglättete Kennzahlen (Nachbarwerte gemittelt, monatliche Strategien über alle 21 Entscheidungstage).
(b) Robust über die Marktphasen: Minimax-Regret über unabhängige Teilzeiträume (in keiner Phase weit vom jeweiligen Bestwert),
zusammen mit Ø MaxDD und schlechtestem Teilzeitraum; keine katastrophalen Drawdowns in der Umgebung (Klippen).
(c) Echte Daten vor Ersatzdaten, wo sie sich widersprechen.
(d) Mitte des robusten Bereichs, auf natürliche Rasterschritte gerundet. Raster jeweils erweitert, bis sie an allen Seiten abfallen.

| Strategie | Parameter | final | Begründung |
|---|---|---|---|
| levGTAA | Momentum | **1/3/6/12 + 3/6/12** | in jeder Rasterzelle vor 1/3/6/9 + 3/6/12 (Sharpe und MaxDD); zwei Ranglisten = Absicherung (nur 3/6/12: tieferer Ø MaxDD) |
| | SMA kurz | **50** (bisher 30) | beim Band 125–225 liegt SMA50 im Bereich 40–50, der Ø MaxDD, MaxDD und schlechtesten Teilzeitraum zugleich erfüllt; beim Band 150–250: Sharpe flach 35–80, Ø MaxDD über 21 Entscheidungstage am besten 50–60, schlechtester Teilzeitraum am besten 40–50 → Schnittmenge 45–55, Mitte 50; Minimax-Regret-Bereich 30–55. SMA30 lag am unteren Rand und ist bei allen drei Kennzahlen etwas schlechter (Sharpe 0,790 statt 0,798, Ø MaxDD −57,0 statt −55,8 %, schlechtester Teilzeitraum 13,1 statt 13,6 %). Die frühere Wahl 30 kam aus einem Randmittel über alle Bänder in einem Raster, das bei 50 endete. |
| | Band SMA lang | **125–225** (unverändert) | Zielkonflikt: 150–250 nur +0,008 Sharpe (Rauschen), aber bei Ø MaxDD (−55,8 vs. −55,5 %), MaxDD (−53,5 vs. −52,9 %) und schlechtestem Teilzeitraum (13,6 vs. 14,1 %) schlechter. Mit fünf Kennzahlen (Sharpe, Ø MaxDD, MaxDD, schlechtester Teilzeitraum, Regret) erfüllt SMA50/125–225 drei, SMA50/150–250 eine, SMA30/125–225 keine. |
| | Vol-Target | **55 %** | Sharpe flach 40–70 % (0,79–0,80), Mitte 55 % (`vt.py`) |
| | Tilt | 40/60 | deine Festlegung |
| levTipsRegime | S&P-SMA | **225** (bisher 280) | Feiner Verlauf 185–265 (`tips_spyfine.py`): 215–235 bei allen Kennzahlen gut (Sharpe 0,77–0,81, ab 2001 0,85–0,92, 2000–03 und 2018–26 gut, Ø MaxDD −56…−59 %), keine Variante unter −65 %; darunter Whipsaw im Bärenmarkt 2000–03 (unter 200 bis −80 %), darüber später Ausstieg in schnellen Crashs (2018–26) → Mitte 225. Unter sechs Regeln (Sharpe gesamt/ab 2001, MaxDD gesamt/ab 2001, keine Klippe, Regret) erfüllt 220/180 fünf, 280/220 eine. |
| | TIPS-SMA | **180** (bisher 220) | geglättet flach 150–200, ab 210 fallend; im S&P-Kern 215–235: 160 nur ab 2001 besser, 1987–2000, 2009–17 und beim MaxDD schlechter, 190 gleichwertig → Mitte 180; die Delle bei 200 ist Rauschen |
| | TLT-SMA | **200** | geglättet flach (Zacken bei 160/200/240 nicht persistent) → Standard |
| | Cooldown | **10** | im S&P-Kern klar am besten (Sharpe 0,813 vs. 0,783 / 0,789), Plateau 8–12 |
| | Varianten | **eine** | zwei/drei gemischte Varianten nicht signifikant besser |
| 1xGTAA | Momentum | **1/3/6/12** | echte Assets 2012–2026: in 94 % der Paare vor 1/3/6/9 (Sharpe 1,12 vs. 0,97, Rückstand 0,18 vs. 0,48); auf Ersatzindizes umgekehrt → echte Daten zählen |
| | Trend | **SMA15 > SMA160** (bisher 8/150) | echte Assets (feines Raster kurz 6–25 × lang 130–190) und Ersatzindizes 1995–2026, sechs Regeln (je Sharpe, Regret, MaxDD): kurz 10–22 × lang 140–180 erfüllt mindestens vier, 15/160 liegt in der Mitte; 8/150 erfüllt zwei. Die beiden Regret-Regeln widersprechen sich (echt: kurz ≈ 12, Ersatz: kurz ≈ 22–28), kein Punkt erfüllt alle. |
| | Cooldown | **10** | Plateau 8–12 → Mitte |
| | Gewichte | 40/60 | frühere Studie (Turnover) |
| MR-Rebound | S | **75–125** | erweitert bis 150–200: ab 125–175 deutlich schlechter (Rückstand 0,29–0,33, MaxDD −47…−52 %); 75–125 kleinster mittlerer Rückstand, bester MaxDD |
| | L | **175–250** | besser als 200–275 (Sharpe 0,811 vs. 0,787) |
| | Rebound | **42/50/56** | flach (0,797–0,802), bester MaxDD |
| | Gate | **100/200/250** | gleichwertig mit 150/200/250 (0,802 vs. 0,797, Rückstand 0,230 vs. 0,232) – kein Grund zum Wechsel |

Keine Änderung ist signifikant besser – das ist bei Plateaus zu erwarten. Die Wahl folgt der Regel, nicht einzelnen Backtest-Rängen.
**Methodischer Zusatz:** Gewählt wird ein Wert, der unter *allen* vernünftigen Auswahlregeln gut abschneidet (`robust_*.csv`), nicht der Sieger einer einzelnen Regel – sonst wechselt der „beste“ Wert mit jeder neuen Sicht.

Umstellung per Stichtag: levTips und 1xGTAA ab dem Schluss vom 27.11.2026 (erster Handel danach am 30.11.), levGTAA ab der Monatsentscheidung zum 30.11.2026 (Vorschau seit 31.10.); davor laufen die alten
Werte (Historie, Performance-Seite, gehaltene Positionen bleiben). Am 27.11. stehen bei levTips alte und neue Regel auf Cash ohne Sperre.

Daten neu aufgebaut am 28.11.2026 (`fetch2.py`, Yahoo bis 27.11.; Fed-TIPS-Kurve, Cleveland-Fed-Inflationserwartung, BoE-Gold);
die gespeicherten Ergebnisse wurden damit exakt reproduziert. Skripte und Tabellen: `lang1987/`.

### Abschlussprüfung 28.11.2026 (keine weitere Optimierung)

| Prüfung | Ergebnis | Folge |
|---|---|---|
| levGTAA Vol-Target-Fenster 21/42/63 – 42/63/84 – 63/84/126 | praktisch identisch (Sharpe 0,888–0,889, MaxDD −52,9 %) | 42/63/84 bleibt |
| levGTAA Tilt 45/55 … 10/90 | glatter, stetiger Verlauf; Plateau 30/70–20/80 (Sharpe 0,80–0,81, Ø MaxDD −53 %), 40/60: 0,791 / −55,5 % | **offene Entscheidung des Nutzers** (40/60 war festgelegt); 30/70 wäre robuster, ohne bekannten ökonomischen Grund für die stärkere Platz-2-Gewichtung |
| 1xGTAA Gewichte 50/50 – 40/60 – 30/70 (echte Assets) | 40/60 und 30/70 gleich (Sharpe 1,16), 50/50 schlechter (1,07) | 40/60 bleibt |
| MR-Tilt 1/2 – 1/3 – 1/4 | 1/2: kleinerer MaxDD (−28,8 vs. −36,2 %), aber CAGR 15,9 statt 17,9 %; 1/3 kleinster Regret | Rendite-Risiko-Präferenz, 1/3–2/3 bleibt |
| MR S/L-Nachbarn | geglättete Umgebung: Sharpe 0,802 / 0,803 / 0,802 (aktuell / S 100–150 / L 200–275), MaxDD −37,6 / −38,5 / −36,3 %; Punkt- und Umgebungssicht widersprechen sich | unverändert |
| levTips Bot gegen Studie | gleiche Daten: 0 von 5.763 Tagen abweichend; Kursreihen ab 2005 identisch; Unterschiede nur durch den späteren Datenstart des Bots (Pfadabhängigkeit der 10-Tage-Sperre) | Logik bestätigt |


## Festlegung 29.11.2026: unabhängige Neuberechnung und neuer Stand aller vier Strategien

Skripte und Tabellen: `studien/festlegung2911/`. **Komplett neuer Code**, keine Bot-Module und keine früheren Studien-Skripte;
nur Rohkurse (`lang1987/fetch*.py`). USD, synthetische Hebel (3 × Tagesrendite − 2 × T-Bill − 0,85 % p. a.), Cash mit T-Bill,
0,1 % Kosten je umgeschichtetem Betrag, Handel zum Schluss des Folgetags, Gewichte laufen zwischen Umschichtungen mit.
Ersatzreihen: 10-jährige Treasury aus `^TNX` (Duration 7,5; Korrelation 0,95 mit IEF), TLT-Signal vor 2002 VUSTX,
TIPS vor 2001 aus TNX minus Breakeven (erwartete Inflation + Inflationsrisikoprämie der Cleveland Fed; gleiches Signal
an 80 % der Tage wie echte TIPS – vor 2001 nur Gegenprobe), EM/EMU/Rohstoffe vor den ETFs VEIEX/VEURX/GSCI.

**Eine Regel für alle Strategien (vor Ansicht der Ergebnisse festgelegt, mittendrin vereinheitlicht und auf alle
angewendet):** Jeder Kandidat wird als Bereichsmittel seiner Nachbarschaft bewertet (keine Einzelwerte, weil die
Flächen zackig sind). Plateau = alle Kandidaten innerhalb 0,01 Sharpe vom besten. Längen-Parameter: Mitte des Plateaus
(größter Abstand zu den Klippen). Nicht geordnete Wahlen (Ranglisten, Bänder bei Gleichstand): schwächste Marktphase.
Für die Festlegung muss ein Wert nicht signifikant besser sein; **künftige Änderungen müssen es sein.**

| Strategie | Parameter | vorher | neu | Begründung |
|---|---|---|---|---|
| levGTAA | SMA kurz | 50 | **40** | ohne Bitcoin 1988–2026 bewertet (der Vorteil von 75–100 stammt nur aus 2–3 Bitcoin-Zyklen ab 2015; die Ø Bitcoin-Quote ist bei allen Längen ~25 %); Plateau 20–55, Mitte 37,5; 35/40 gleichauf, 40 mit besserer schwächster Phase (0,656 vs. 0,650); mit Bitcoin +0,008 Sharpe ggü. 50 (SE 0,010) |
| levGTAA | Ranglisten, Band, VT, Tilt | 1/3/6/12+3/6/12, L 125–225, 55 %, 40/60 | unverändert | 1/3/6/12 bei allen 9 SMA-Längen vor 1/3/6/9; Band und VT flach; Tilt Vorgabe |
| levTipsRegime | S&P-SMA / TIPS-SMA | 225 / 180 (davor 280 / 220) | **260 / 160** | Plateau S&P 250–275 × TIPS 140–170 (Kennzahl: Mittel aus Sharpe 1987–2026 und 2001–2026, Nachbarschaft ±20), Schwerpunkt 262,5/157; TIPS zweigipflig (140–160 und 200–220, Senke 170–190), 140–160 bei allen vier Kennzahlen knapp vorn; 225/180 war nicht besser als 280/220 |
| levTipsRegime | TLT-SMA, Cooldown | 200, 10 | unverändert | am neuen Punkt jeweils am besten (Sharpe 0,850) |
| 1xGTAA | SMA kurz / lang | 15 / 160 (davor 8 / 150) | **10 / 170** | zwei Datenbasen gleich gewichtet (Ersatzindizes 1996–2026, echte ETFs 2013–2026); Plateau kurz 5–20 × lang 150–200, Schwerpunkt 11/170 |
| 1xGTAA | Momentum, Cooldown, Tilt | 1/3/6/12, 10, 40/60 | unverändert | 3/6/12 gewinnt auf Ersatzindizes, 1/3/6/12 auf echten ETFs (Gleichstand) → schwächste Phase → 1/3/6/12; Cooldown 10 einziger Wert im Plateau (0,906; 15: 0,877; 8: 0,847) |
| MR-Rebound | Lang-SMA-Band / Gate | 175–250 / SMA100/200/250 | **200–275 / SMA200** | volles Raster 216 Kombinationen (S × L × R × Gate × Gewichtung, 5 Entscheidungstage); S 75–125 und R 42/50/56 klar am besten; Plateau L 200–275/G 200, L 200–275/G 100/200/250, L 175–250/G 200 → Mitte; Sharpe 0,710 statt 0,699, MaxDD −35 % statt −40 %, schwächste Phase 0,29 statt 0,26 |
| MR-Rebound | Gewichtung | 1/3–2/3 | unverändert | 1/2–1/2 gleiche Sharpe, nur weniger Exposure (CAGR −1,6 Pp.); Rendite-/Risiko-Vorgabe wie der levGTAA-Tilt |

**Wichtige Einzelergebnisse**

- levGTAA ohne Bitcoin 1988–2026, Sharpe je SMA kurz: 20 0,645 · 30 0,661 · 35 0,665 · **40 0,666** · 45 0,661 · 50 0,657 · 60 0,651 · 75 0,644 · 100 0,647.
  Bitcoin-Zeit 10/2015–11/2026 mit Bitcoin: 50 1,08 · 100 1,20; ohne Bitcoin im selben Zeitraum: 50 0,58 · 100 0,63 · 20 0,63.
  Einzel-Trendfilter: Nasdaq am besten bei 30–50, Gold 30–75.
- levTipsRegime Endkandidaten (Einzelpunkt, Cooldown 10, TLT 200): 260/160 Sharpe 0,822 (2001+: 0,989), MaxDD −50 %;
  225/180 0,736 (0,898), −57 %; 280/220 0,787 (0,895), −50 %. Am 27.11.2026 ergeben alle drei Cash → kein Handel durch die Umstellung.
- 1xGTAA: alte Werte 15/160 Platz 14, 8/150 Platz 29 von 144 (mittlerer Rang über drei Glättungsbreiten).
- MR-Rebound Haupteffekte (Mittel über alle anderen Dimensionen): S 75–125 0,674 vs. 0,646/0,640; R 42/50/56 0,665 vs. 0,651/0,643;
  L 200–275 0,657 ≈ 175–250 0,656 > 150–225 0,646; Gate 100/200/250 = 200 0,664 > 200/250/300 0,657 > 50/100/150 0,628.

**Umsetzung und Prüfung:** levGTAA und MR-Rebound ab der Monatsentscheidung zum 30.11.2026 (Stichtag 31.10.2026),
levTipsRegime und 1xGTAA ab dem Schluss vom 27.11.2026 (an diesem Tag gleicher Zustand wie vorher: levTips Cash,
1xGTAA in der Sperre). Dashboard-Pipeline mit den geänderten Bots: alle Entscheidungen vor den Stichtagen identisch
(0 abweichende Zellen in rund 12.000 Zeilen); die heute angezeigten Werte (84 Prüfwerte: Kurse, Renditen, SMA, Abstände,
Trendanteile, Rangfolge, MR-Quoten aus allen 11.628 Varianten) unabhängig aus frischen Yahoo-Kursen nachgerechnet, ohne Abweichung.

### Zweitrechnung 29.11.2026 (levTipsRegime und 1xGTAA, nochmals unabhängig)

Skripte: `studien/festlegung2911/zweitrechnung/`. Erneut neuer Code (Schleife je Kombination statt vektorisiert), **frisch
geladene Yahoo-Daten** und teils andere Ersatzreihen (Anleihe vor IEF: VFITX statt TNX-Formel; TIPS-Ersatz mit Duration 8;
Produktkosten 0,95 % statt 0,85 % p. a.; lange levTips-Reihe ab 1993 statt 1987). Gleiche vorab festgelegte Regel
(Plateau innerhalb 0,01, Schwerpunkt). Neu: **Block-Bootstrap** (300 Ziehungen, Blöcke im Mittel 126 Handelstage) der Plateau-Mitte.

| | 1. Rechnung | 2. Rechnung | Bootstrap-Median (25–75 %) | Ergebnis |
|---|---|---|---|---|
| levTips S&P-SMA | 262,5 | 259,4 | 259 (248–268) | **260 bestätigt** |
| levTips TIPS-SMA | 157 | 163,1 (5er-Raster) | 163 (158–169) | **160 bestätigt** (Mittel beider Rechnungen 160) |
| 1xGTAA SMA kurz | 11,0 | 11,7 | 11,6 (8,9–16,1) | **10 bestätigt** (im Plateau, Abweichung < Unsicherheit) |
| 1xGTAA SMA lang | 170,4 | 179,5 | 173,8 (161–198) | **170 bestätigt** (geglättet 0,893 bei Plateau-Maximum 0,894) |

Nebenparameter in der Zweitrechnung: levTips TLT 200 und Cooldown 10 jeweils am besten (0,887); 1xGTAA Cooldown 10 am besten
(0,902), Momentum 1/3/6/12 gleichauf mit 3/6/12 (0,902 vs. 0,896), schwächste Phase besser (0,834 vs. 0,809) → 1/3/6/12.
Der Bootstrap zeigt auch, wie ungenau sich solche Längen grundsätzlich bestimmen lassen (TIPS 80-%-Bereich 153–209,
1xGTAA lang 154–219): Werte innerhalb dieser Bereiche sind nicht unterscheidbar, deshalb gilt für spätere Änderungen
die Signifikanz-Hürde.

## Endgültige Festlegung 30.11.2026: dritte Rechnung, Out-of-Sample-Test, Stabilitätsregel

Skripte: `studien/festlegung2911/drittrechnung/` (levGTAA, MR-Rebound, Out-of-Sample) und `zweitrechnung/` (levTips, 1xGTAA).
Frische Yahoo-Daten, neuer Code, andere Ersatzreihen und Kosten als in den beiden ersten Rechnungen.

**Methode (vorab festgelegt, für alle vier Strategien gleich):**
1. Bereiche statt Einzelpunkte: Bewertung als Mittel der Nachbarschaft.
2. Plateau = alle Kandidaten innerhalb 0,01 Sharpe vom besten; Kandidat = Plateau-Mitte.
3. Block-Bootstrap (300 Ziehungen, Blöcke im Mittel 126 Tage): Unsicherheitsbereich der Plateau-Mitte.
4. Out-of-Sample: Wahl in einer Zeithälfte, Prüfung in der anderen.
5. **Stabilitätsregel:** Liegt der geltende Wert im Plateau und im mittleren Bootstrap-Bereich (25–75 %), bleibt er.
   Eine Änderung braucht einen signifikanten Vorteil (gepaarter Bootstrap, z > 2, in langer Historie und Echtdaten-Phase).

**Kernbefund Out-of-Sample:** Die Wahl innerhalb der Plateaus hat keine Vorhersagekraft. Korrelation der Sharpe-Profile zwischen den
Zeithälften: levGTAA SMA kurz −0,57; levTips +0,39 (geglättet); 1xGTAA Ersatzindizes −0,82, echte ETFs +0,28; MR-Rebound L-Band −0,44.
Die genaue Länge ist aus den Daten nicht bestimmbar; bestimmbar ist nur der Bereich. Deshalb Plateau-Mitte und danach einfrieren.

| Strategie | Parameter | Wert | Plateau (3. Rechnung) | Bootstrap 25–75 % | Ergebnis |
|---|---|---|---|---|---|
| levGTAA | SMA kurz | 40 | 25–100 (ohne BTC; ≤ 20 schlechter) | 35–86 (Median 50) | bleibt |
| levGTAA | Momentum | 1/3/6/12 + 3/6/12 | – | 1/3/6/9 − 1/3/6/12: ohne BTC z +1,1, mit BTC z −0,8 | bleibt (kein signifikanter Unterschied) |
| levGTAA | Band SMA lang | 125–225 | 100–200 bis 150–250 alle 0,621–0,626 | – | bleibt |
| levGTAA | Vol-Target | 55 % | 40–70 % und ohne alle 0,805–0,813 (mit BTC) | – | bleibt |
| levTips | S&P-SMA | 260 | 240–275 | 248–268 (Median 259) | bleibt |
| levTips | TIPS-SMA | 160 | 155–170 | 158–169 (Median 163) | bleibt |
| levTips | TLT-SMA / Cooldown | 200 / 10 | jeweils bester Wert (0,887) | – | bleibt |
| 1xGTAA | SMA kurz / lang | 10 / 170 | 5–20 / 150–240 | 8,9–16,1 / 161–198 | bleibt |
| 1xGTAA | Momentum / Cooldown | 1/3/6/12 / 10 | 3/6/12 gleichauf (0,896 vs. 0,902); Cooldown 10 bester (0,902) | – | bleibt |
| MR | S-Band | 75–125 | Bandbeginn 70–80 bester Bereich | – | bleibt |
| MR | L-Band | 200–275 | Bandbeginn 180–230, Mitte 205 | 175–220 (Median 210) | bleibt |
| MR | Rebound / Gate | 42/50/56 / SMA200 | jeweils bester Wert (0,705) | – | bleibt |

**Endgültiger Stand 30.11.2026 = Stand der Festlegung 29.11.2026, unverändert.** Ab jetzt gilt die Signifikanz-Hürde.

## Nachtrag 30.11.2026 (2): Overfitting-Tests und ganzzahlige Plateau-Mitten (levTipsRegime 262/163, 1xGTAA 13/167)

Skripte: `studien/festlegung2911/viertrechnung/` (frische Daten aus `zweitrechnung/data.py`).

**Overfitting- und Robustheitstests (alle vier Strategien):**

| Test | levGTAA | levTips | 1xGTAA | MR-Rebound |
|---|---|---|---|---|
| Monte-Carlo-Permutation (200×; Tagesrenditen gemeinsam umgeordnet, Raster jeweils neu optimiert) | p = 0,04 | p = 0,005 | p = 0,005 | p = 0,01 |
| Deflated Sharpe Ratio | – | ≈ 1,0 | ≈ 1,0 | – |
| CSCV-PBO der Punktwahl (16 Blöcke, 400 Aufteilungen) | – | 0,23–0,56 | 0,82–0,92 (Ersatz) / 0,22–0,33 (ETFs) | – |
| OOS-Korrelation der Profile zwischen Zeithälften | −0,57 | +0,39 | −0,82 / +0,28 | −0,44 |
| Walk-Forward (jährlich neu wählen) vs. Mittel aller Varianten | – | 0,83 vs. 0,83 | 0,67 vs. 0,68 | – |

Ergebnis: Die Strategien haben echten Vorteil (Permutation, DSR); welche Länge innerhalb des Plateaus gewählt wird, ist
aus den Daten nicht bestimmbar (PBO, OOS, Walk-Forward). Richtig ist daher die Plateau-Mitte, einmal festgelegt und eingefroren.
Ensembles über das Plateau wären noch robuster (levTips 81er-Ensemble Sharpe 0,845/0,925 vs. Median der Einzelwerte 0,808/0,878),
gewählt wurde aber bewusst ein Einzelwert (einfacher Handel).

**Ganzzahlige Plateau-Mitten im Feinraster** (die Werte vom 29.11. waren auf das Raster gerundet):
- levTipsRegime: Raster S&P 200–320 × TIPS 110–240 in 2er-Schritten (4.026 Kombinationen). Plateau S&P 240–274 × TIPS 154–172
  (vollständig im Inneren), Mitte **262,2 / 163,2 → 262 / 163**; Bootstrap-Median 258/163; nur 1993+ 259/161; nur echte TIPS 261/164;
  Minimax-Regret 272/170. TLT 200 und Cooldown 10 bestätigt (Cooldown zackig: 5 0,852 · 10 0,877 · 15 0,897; in der Vorrechnung 12 0,818).
  Geglättet sind 260/160 und 262/163 gleich (0,872); die Einzelpunkt-Backtests unterscheiden sich um 0,06 Sharpe (Zufall einzelner Kreuzungen).
- 1xGTAA: Raster kurz 1–30 (1er) × lang 110–270 (4er), beide Datenbasen. Plateau 6–24 × 142–226 (vollständig im Inneren), Mitte
  **13,49 / 166,94 → 13 / 167**; Bootstrap-Median 13,7/166,3. Das frühere Raster (5, 8, 10, 12, 15, 18, 20, 25, 30; lang 100–250 in 10ern)
  war unten dichter und zog die Mitte auf 10–11. Momentum 1/3/6/12 (gleichauf mit 3/6/12) und Cooldown 10 bestätigt.
- Umsetzung ab dem Schluss vom 27.11.2026 (Stichtag unverändert): levTips Cash ohne Sperre, 1xGTAA in der Sperre → keine Änderung der
  Positionen; alle Entscheidungen davor identisch (geprüft).

### Gemeinsame Rundung auf das 5er-Raster (30.11.2026): levTipsRegime 265/165, 1xGTAA 10/165, levGTAA 40

Fein suchen (1er/2er-Schritte), dann auf 5er runden – aber **nicht jeden Parameter einzeln**: Einzelrundung kann den Punkt
diagonal in eine Ecke schieben (z. B. kurz hoch, lang runter) und bei 1xGTAA das Verhältnis der Linien verändern. Stattdessen
werden die 5er-Punkte um die Mitte gemeinsam bewertet: geglätteter Wert genau am Punkt (aus dem feinen Raster) und **Anteil der
Bootstrap-Ziehungen (300), in denen der Punkt im Plateau liegt**. Gewählt wird der Punkt mit dem höchsten Anteil. Das ist robuster
als die geometrische Mitte, wenn das Plateau schief oder zweigipflig ist.

- **levTipsRegime:** 265/165 49 % (geglättet 0,874, höchster Wert) · 260/165 45 % · 260/160 45 % · 265/160 44 % · 255/160 44 % ·
  270/170 24 %. Streuung der Plateau-Mitte ±18 (S&P) / ±20 (TIPS). → **S&P 265 / TIPS 165** (Mitte 262,2/163,2).
- **1xGTAA:** Einzelrundung 13,5 → 15 und 166,9 → 165 ergäbe 15/165 mit nur 27 %. Die Fläche fällt zu größeren kurzen SMAs schneller ab
  (kurz 8–12 je 38–42 %, 13: 34–35 %, 15–16: 26–30 %). Profil des langen SMA bei kurz 10: 140 16 % · 150 40 % · **155 42 %** · 160 39 % ·
  165 38 % · 170 31 % · 180 23 % · 190–205 9–12 % · 215–220 29–30 % (zweiter, schwächerer Hügel – deshalb wirkt das Plateau 142–226 so breit;
  die robuste Spitze ist 150–165). Paarvergleich siehe unten → **SMA10 / SMA160**. Cooldown 10 (0,898) und Momentum 1/3/6/12 (gleichauf mit 3/6/12) am Punkt bestätigt.
- **levGTAA (gleichmäßiges Raster 20–100):** frische Rechnung Plateau 20–100 mit Mitte 60 – die Mitte liegt aber in einer Senke
  (60–80 nur 22–28 % im Plateau); zwei gute Bereiche 35–40 (bis 57 %) und 90–100 (~50 %). Erste Rechnung: Spitze 35–40 (66–67 %).
  Beide gemittelt: S35 62 %, S40 60 % (Unterschied innerhalb ±3 Pp. Zufallsschwankung) → **SMA40 bleibt**.

**Gepaarter Bootstrap (400 Ziehungen, gleiche Ziehungen für beide Punkte; gemessen wird, wie zuverlässig ein Punkt im Plateau liegt):**
levTips 265/165 gegen 260/160: +8,8 Pp. (z 3,6), gegen 280/220: +50,7 Pp. (z 16,7) · 1xGTAA 10/155 gegen 10/170: +15,5 Pp. (z 6,1),
gegen 15/160: +16 Pp. (z 5,6), gegen 10/165: gleichauf (z 0,4) · levGTAA S35 gegen S40: gleichauf (z 0,7), S40 gegen S50: +18,9 Pp. (z 11,3).
Die geglätteten Sharpe-Werte dieser Punkte unterscheiden sich dabei nur um wenige Tausendstel – der Test misst Robustheit, nicht Rendite.

**Endgültiger Stand 30.11.2026:** levGTAA SMA35 (übrige Parameter unverändert; siehe Entscheidung 30–50 unten) · levTipsRegime S&P-SMA 265 / TIPS-SMA 165 / TLT 200 /
Cooldown 10 · 1xGTAA SMA10 > SMA160, Momentum 1/3/6/12, Cooldown 10 · MR-Rebound S 75–125, L 200–275, R 42/50/56, Gate 200.

**Paarvergleiche (30.11.2026), vorab festgelegte Kriterien:** Leistung (Sharpe, Sortino, CAGR, MaxDD, Calmar), gepaarter Block-Bootstrap
der Sharpe-Differenz (1.000 Ziehungen), Teilzeiträume (6) und Blöcke (16), Halbzeiten, Robustheit (geglätteter Wert, schlechtester Nachbar,
gepaarter Bootstrap-Anteil im Plateau). Regel: signifikanter Leistungsvorsprung (|z| > 2) entscheidet; sonst signifikanter Robustheitsvorsprung;
sonst Gleichstand → geltender Wert.
- levGTAA SMA35 vs. SMA40 (zwei Rechenwege, je mit/ohne Bitcoin): Sharpe-Differenz ≤ 0,001, z −0,29 … +0,17, Halbzeiten kippen,
  Robustheit z 0,7 → Gleichstand → **SMA40 bleibt**.
- 1xGTAA lang 155 vs. 160 (kurz 10): Ersatzindizes 0,690 vs. 0,709 (z −1,3; 160 besser in 12/16 Blöcken, beide Hälften), echte ETFs
  1,063 vs. 1,084 (z −1,0; 14/16 Blöcke); Robustheit 46 % vs. 46 % (z 0,6) → kein Kriterium spricht für 155, Leistung und Beständigkeit
  einheitlich für 160 → **160**.
- 1xGTAA kurz 10 vs. 15: Leistung uneinheitlich (bei lang 155 15 knapp vorn, bei lang 160 10 vorn; alle |z| < 1); Robustheit 10/160 46 % vs.
  15/160 38 % (z 2,65), 10/155 vs. 15/155 46 % vs. 40 % (z 2,0) → **10**.
- Endgültig: **1xGTAA SMA10 > SMA160**.

**Unabhängige Schlussprüfung (30.11.2026): White's Reality Check** – ist irgendeine Alternative im Raster signifikant besser als der
festgelegte Wert (mit Mehrfachtest-Korrektur)? 1.000 Ziehungen, Blocklängen 63/126/252 Tage, neue Zufallszahlen.

| Strategie / Datenbasis | Alternativen | festgelegt besser als | bester Alternativwert (Vorsprung, z einzeln) | Reality Check p (63/126/252) |
|---|---|---|---|---|
| levTips 265/165, 1993–2026 | 182 | 85 % | 220/160 (+0,056, z 0,85) | 0,86 / 0,84 / 0,83 |
| levTips 265/165, 2001–2026 | 182 | 91 % | 220/160 (+0,075, z 0,88) | 0,79 / 0,78 / 0,77 |
| 1xGTAA 10/160, Ersatzindizes | 1.230 | 35 % | 28/150 (+0,073, z 1,74) | 0,63 / 0,61 / 0,56 |
| 1xGTAA 10/160, echte ETFs | 1.230 | 97 % | 13/158 (+0,022, z 1,53) | 1,00 / 0,99 / 0,99 |
| levGTAA S40 ohne BTC (frisch / erste Rechnung) | 16 | 100 % / 100 % | S35 (−0,001) | 0,98 / 0,96 |
| levGTAA S40 mit BTC | 16 | 50 % | S95 (+0,017, z 0,48) | 0,54 |
| MR-Rebound | 24 | 88 % | L 220–295 (+0,003, z 0,17) | 1,00 |

Keine Alternative ist signifikant besser. Bei 1xGTAA (Ersatzindizes) haben 18 von 1.230 Alternativen einzeln z > 2 – zufällig erwartet ≈ 28;
sie liegen alle im selben Bereich (kurz 5–14, lang 142–170) und sind auf den echten ETFs im Mittel schlechter (−0,009). Über beide
Datenbasen ist 10/160 besser als 89 % aller Alternativen. **Die festgelegten Parameter sind damit bestätigt.**

**levGTAA SMA kurz 30–50, endgültige Entscheidung (30.11.2026).** Vorab festgelegt: Ein Wert ersetzt den geltenden (40) nur bei signifikant
besserer Leistung oder – wenn die Leistung gleichauf ist – signifikant besserer Robustheit. Zwei unabhängige Rechnungen, mit/ohne Bitcoin.
- Leistung: alle gleichauf – gegen S40: S30 z −0,22/−0,25/−0,39, S35 z −0,28/+0,17/−0,15, S45 z −1,07/−1,36/−0,93, S50 z −0,61/−0,84/−0,98;
  in 16 Blöcken je 5–8 Siege, Hälften kippen. Overfitting: Reality Check findet keinen signifikant besseren Wert.
- Robustheit (Anteil von 2.000 Bootstrap-Ziehungen im Plateau, beide Rechnungen ohne Bitcoin): S30 56,0 % · **S35 61,1 %** · S40 57,5 % ·
  S45 51,3 % · S50 42 %. S35 gegen S40 +3,5 Pp. (z 6,9; Teilläufe +3,8 und +3,2). Ein früherer Lauf mit nur 400 Ziehungen (+0,8 Pp.) war zu klein.
- Plateau: 35 und 40 in beiden Rechnungen im Plateau; Mitte der ersten Rechnung 37,5; Hauptgipfel der frischen Rechnung 35–40.
- → **SMA35** (ab der Monatsentscheidung zum 30.11.2026; alle früheren Entscheidungen und die November-Vorschauen unverändert, durchweg Cash).

## Nachtrag 30.11.2026 (3): 1xGTAA – Geldmarkt-Baustein und Cash im EUR-Geldmarkt (XEON), Signal bleibt BIL

Skripte: `studien/festlegung2911/viertrechnung/cashvar.py`, `hurdle.py` (Entscheidungen mit dem Bot-Code, Kurve mit `equity.simulate`,
echte Produkte in EUR, 12/2014–11/2026; USD-Geldmarkt zusätzlich bereinigt als BIL × USD/EUR, weil XFFE.DE bei Yahoo Fehlkurse hat).

| Variante | Rangliste | Geldmarkt-Baustein gehalten als | leere Plätze | CAGR | Vola | Sharpe | Sortino |
|---|---|---|---|---|---|---|---|
| bisher Bot/Signalseite | 7 (Hürde BIL) | USD-Geldmarkt | USD-Geldmarkt | 15,62 % | 12,66 % | 1,158 | 1,658 |
| bisher Performance-Seite | 7 | USD-Geldmarkt | XEON | 15,54 % | 12,43 % | 1,173 | 1,679 |
| **neu** | **7 (Hürde BIL)** | **XEON** | **XEON** | 15,49 % | **12,32 %** | **1,179** | **1,686** |
| Signal XEON (EUR) statt BIL | 7 | XEON | XEON | 14,93 % | 12,33 % | 1,138 | 1,625 |
| Signal XEON in USD | 7 | XEON | XEON | 15,26 % | 12,30 % | 1,163 | 1,662 |
| ohne Geldmarkt-Baustein | 6 | – | XEON | 14,87 % | 12,37 % | 1,131 | 1,614 |

Gepaarter Bootstrap: alle Unterschiede nicht signifikant (z 0,3–0,9). Entscheidung nach Logik, gestützt von allen Kennzahlen:
- Die Hürde gehört in die Währung der Signale (alle USD) → Signal BIL. Mit XEON als Signal wirkt sie kaum (EUR-Zins 2015–2022 negativ,
  12-M-Rendite seit 2012 nur an 38 % der Tage > 0; Baustein nur an 1 % der Tage im Portfolio statt 6 %).
- Gehalten wird Euro-Geld: Cash ist für einen Euro-Anleger nur in Euro risikolos; der USD-Geldmarkt ist eine Dollar-Position
  (~9 % Wechselkurs-Vola p. a.), sein Mehrertrag seit 2014 kam aus der Euro-Schwäche, in den schlechtesten Aktienmonaten schützte er kaum.
- Ein USD-Geldmarkt-Baustein bei EUR-Cash (Variante 2) bringt nichts gegenüber „alles XEON“: Der Nutzen des Bausteins ist die Hürde, nicht der Dollar.
Umsetzung: nur Produkt (Bot `CASH_USD` → XEON, Dashboard Signalseite und Performance-Seite); Signale, Regeln, Parameter und alle
Entscheidungen unverändert (geprüft: 0 Abweichungen).

Ausführliche Auswertung inkl. Signalwährung (USD vs. EUR), Entscheidung und offene Punkte: `studien/1xgtaa_geldmarkt_waehrung.md`.

## Nachtrag 15.12.2026: Anleihe-Signal TLT oder IEF? (Invest in beiden Fällen 3x IEF)

Frage: Beide Strategien halten im Anleihe-Baustein 3x IEF (3TYL, 7–10 Jahre), entscheiden aber mit TLT (20+ Jahre). Wäre IEF als
Signal besser? Alles andere unverändert. Skripte `studien/signal1512/` (Kosten wie kalibriert: 3x S&P 3,07 %, 3x IEF 0,86 %,
3x Nasdaq 1,65 %, 3x Gold 4,22 % p. a.; 0,1 % je Seite). Vor 2002 gibt es weder TLT noch IEF: TLT-Signal = VUSTX (Vanguard Long-Term
Treasury), IEF-Signal = aus der 10-J.-Rendite (^TNX) nachgebildet, Gegenprobe VFITX (Vanguard Intermediate Treasury).

**levTipsRegime** (Bot-Kern auf echten Daten: TLT-Variante an 5.628 Tagen identisch mit der Bot-Historie):

| 1988–12/2026 | TLT (Bot) | IEF | IEF (VFITX) | | ab 10/2004 (echte Reihen) | TLT | IEF |
|---|---|---|---|---|---|---|---|
| CAGR | **24,67 %** | 22,37 % | 22,40 % | | CAGR | **28,89 %** | 26,81 % |
| Sharpe | **0,740** | 0,685 | 0,685 | | Sharpe | **0,883** | 0,833 |
| MaxDD | **−52,6 %** | −55,5 % | −58,6 % | | MaxDD | −52,6 % | −52,6 % |
| Calmar / UPI | **0,469 / 1,17** | 0,403 / 0,91 | 0,382 / 0,86 | | Calmar / UPI | **0,549 / 1,74** | 0,509 / 1,55 |
| längste Unterwasser-Phase | **3,7 J.** | 8,0 J. | 8,1 J. | | schlechtestes Jahr | −22,4 % | −22,7 % |
| schlechtestes Jahr | **−22,6 %** | −35,4 % | −35,4 % | | Wechsel p. a. | 5,91 | 6,36 |

Teilzeiträume (CAGR TLT / IEF): 1988–99 gleich · 2000–09 17,7 / 12,4 % · 2010–19 26,2 / 24,6 % · 2020–26 38,2 / 35,5 %.
Jahre mit Unterschied: TLT besser in 9 (2000 +24 Pp., 2023 +28 Pp., 2015 +12 Pp., 2004 +11 Pp., 2008 +10 Pp.), IEF in 4 (max. +4 Pp.).
Gepaarter Bootstrap IEF − TLT: Sharpe −0,055 [−0,104; −0,016], P(IEF besser) 0,15 % = 3 von 2.000 Ziehungen (ab 2004: −0,051, 0,95 %); CAGR −2,3 Pp. [−4,3; −0,6].
Grund: TLT reagiert auf Zinsänderungen etwa doppelt so stark wie IEF und kreuzt seine SMA200 früher und eindeutiger. IEF liegt öfter
knapp über der Linie, schaltet häufiger in den Anleihe-Zustand (8,8 % statt 6,8 % der Tage) und erwischt mehr Fehlsignale.
→ **TLT bleibt** (deutlich und statistisch gesichert besser).

Heutiges Signal (Schluss 14.12.2026): beide Varianten **3x IEF** (TLT +0,51 % über SMA200, IEF +0,51 %; TIP −0,49 % unter SMA165,
S&P −3,14 % unter SMA265). Die IEF-Variante wäre schon seit dem Schluss vom 25.11.2026 in 3x IEF gewesen.

**levGTAA** (aktuelle Regel; Monatsentscheidung November = 100 % Cash wie der Bot):

| | 1988–12/2026 TLT (Bot) | IEF | IEF (VFITX) | ab 2004 TLT | IEF |
|---|---|---|---|---|---|
| CAGR | **29,41 %** | 28,68 % | 27,59 % | **33,80 %** | 32,64 % |
| Vola | 33,2 % | 33,6 % | 33,5 % | 34,7 % | 35,5 % |
| Sharpe / Sortino | **0,855 / 1,221** | 0,832 / 1,184 | 0,808 / 1,148 | **0,963 / 1,373** | 0,925 / 1,311 |
| MaxDD | −57,1 % | −56,8 % | −56,3 % | −53,1 % | −52,8 % |
| Calmar / UPI | 0,515 / 1,25 | 0,505 / 1,23 | 0,490 / 1,07 | 0,636 / 1,61 | 0,618 / 1,54 |
| schlechtestes Jahr | −49,1 % | −45,9 % | −43,3 % | −30,3 % | −30,3 % |
| positive Monate | 61,8 % | 60,9 % | 60,7 % | 62,3 % | 61,6 % |

Mittel über 21 Entscheidungstage je Monat: Sharpe 0,781 vs. 0,786 (1988+), 0,867 vs. 0,865 (2004+); IEF besser an 13 bzw. 8 von 21.
Ohne Bitcoin: 20,8 vs. 20,9 % CAGR. Jahre: TLT besser in 16, IEF in 15 (Vorsprung TLT vor allem 2020: +77 Pp.).
Bootstrap IEF − TLT: Sharpe −0,022 [−0,081; +0,025], P(IEF besser) 26 % (ab 2004: 25 %). Anleihe-Gewicht in 20 % der Monate verschieden.
→ **Gleichwertig, kein belastbarer Unterschied; TLT bleibt** (wie Runde 33). Ein Wechsel würde nur Datenrauschen folgen.

## Nachtrag 15.12.2026 (2): Cash-Puffer mit Cash-Wächter, Rechner ohne Hin-und-her

Anlass: Kauf 3x IEF in LevTipsRegime (aus XEON), danach 0,77 % Cash statt des Solls 1,00 %; der Rechner wollte sofort 3 Stück
zurückverkaufen. Ursache: Der Rechner plante den Kauf zum Referenzkurs; Spread und Kursbewegung bis zur Ausführung (hier rund 0,2 %
des Kaufs) gingen voll zu Lasten des Puffers, und schon 10 % unter dem Soll verlangte er eine eigene Verkaufsorder.

Simulation levTipsRegime (Bot-Regel, Gebühren wie bei wikifolio täglich aus dem Cash; `cashsim.py`), ab 10/2004:

| Puffer beim Auffüllen | nur bei Signalwechsel auffüllen: Episoden mit Cash < 0 | mit Cash-Wächter: Cash < 0 | Wächter-Auffüllungen p. a. | Ø Cash |
|---|---|---|---|---|
| fest 0,5 % | 21 | 0 | 5,3 | 0,37 % |
| fest 0,75 % | 18 | 0 | 2,4 | 0,56 % |
| fest 1 % | 14 | 0 | 1,7 | 0,76 % |
| Regel (an der HWM 1 %, darunter weniger) | 27 | 0 | 3,2 | 0,46 % |
| fest 1,5 % | 9 | 0 | 0,8 | 1,16 % |

(1988+: mit Wächter bei festem Puffer nie negativ, mit der Regel an einem einzigen Tag knapp unter 0.) Ohne Wächter reicht kein Puffer – levTipsRegime handelt oft monatelang nicht. Mit Wächter
(warnt 2 Handelstage vorher) entscheidet der Puffer nur, wie oft eine kleine Extra-Order nötig wird. Start an der HWM in 3x IEF:
mit 0,77 % meldet sich der Wächter in 15 % der Fälle vor dem nächsten Wechsel, mit 1 % in 12 % (im Markt-Zustand 52 % vs. 39 %).
→ Regel bleibt (Soll an der HWM 1 %), aber: **keine eigene Order nur fürs Cash, solange es zwischen der Hälfte des Solls und
Soll + 0,3 Pp. liegt**; aufgefüllt wird beim nächsten Handel oder wenn der Wächter warnt. Käufe plant der Rechner jetzt mit
0,2 % Spread-Reserve (Käufe +0,2 %, Verkäufe −0,2 %), damit der Puffer nach der Ausführung steht. levGTAA füllt ohnehin jeden Monat auf.

## Nachtrag 15.12.2026 (3): levTipsRegime – Cooldown nur in eine Richtung?

Vorschlag aus der Community: Abstieg auf der Risikoleiter (Markt → 3x IEF → Cash) jederzeit erlauben, nur der Aufstieg hält die
10-Tage-Sperre ein. Getestet gegen den Bot (Sperre in beide Richtungen), die Umkehrung (nur Abstieg gesperrt) und ohne Sperre;
alles andere wie der Bot (265/165/TLT-200, Signal Schluss d, Handel d+1, 0,1 % je Seite, 3x S&P 3,07 %, 3x IEF 0,86 % Restkosten).
Prüfung: die Sperre in beide Richtungen ist an allen 10.569 Tagen identisch mit `levspybits.machine`. Skripte `studien/signal1512/coolasym.py`, `coolrob.py`.
Ein Wechsel während der Sperre startet sie neu (Gegenprobe ohne Neustart: gleiche Aussage).

| 04/1987–12/2026 | beidseitig (Bot) | nur Aufstieg gesperrt | nur Abstieg gesperrt | ohne Sperre |
|---|---|---|---|---|
| CAGR | **23,63 %** | 21,26 % | 20,94 % | 19,81 % |
| Vola | 33,2 % | **31,2 %** | 36,6 % | 33,3 % |
| Sharpe / Sortino | **0,716 / 1,010** | 0,679 / 0,947 | 0,624 / 0,861 | 0,621 / 0,861 |
| MaxDD | **−52,6 %** (12/24–04/25) | −55,2 % (04/10–06/12) | −68,4 % (Corona) | −61,9 % |
| Calmar / UPI | **0,449 / 1,09** | 0,385 / 1,00 | 0,306 / 0,80 | 0,320 / 0,72 |
| schlechtestes Jahr | **−22,6 %** | −30,6 % | −32,3 % | −37,3 % |
| Wechsel p. a. / binnen 10 Tagen zurück | 5,3 / 0 | 6,9 / 73 | 6,9 / 88 | 12,3 / 351 |

Ab 10/2004 (echte Reihen): Bot 28,89 % / Sharpe 0,883 / −52,6 %; nur Aufstieg gesperrt 21,62 % / 0,734 / −55,2 %; nur Abstieg gesperrt
24,78 % / 0,737 / −68,4 %. Bootstrap (nur Aufstieg gesperrt minus Bot): Sharpe −0,036, P(besser) 22 % ab 1987; −0,150, P 0 % ab 2004.
Teilzeiträume (CAGR Bot / nur Aufstieg): 1987–99 19,0 / 22,8 % · 2000–09 17,7 / 16,9 % · 2010–19 26,2 / 20,1 % · 2020–26 38,2 / 26,7 %.
Krisen: hilft in langsamen Bärenmärkten (Dotcom 2000–02 −13,8 statt −38,3 %, Crash 1987 +1,7 statt −7,9 %, 2022 +3,5 statt −2,2 %),
gleich bei schnellen Crashs (Corona −18,6 %, Zoll 2025 −45 bis −48 % in allen Varianten), kostet in V-Erholungen (2020 −45 Pp., 2023 −41 Pp.):
Nach einem Aufstieg kippt das Signal oft schon am nächsten Tag zurück, der Abstieg ist erlaubt, danach ist der Wiedereinstieg 10 Tage gesperrt.
Robust: bei 0,2 und 0,3 % Kosten und mit den alten Linien 280/220 liegt der Bot vorn. Sperrlänge (ab 1987, Bot / nur Aufstieg gesperrt):
10 Tage Sharpe 0,716 / 0,679; 15 Tage 0,729 / 0,729 (CAGR 23,8 / 22,6 %, MaxDD −56,9 / −53,8 %); 20 Tage 0,688 / 0,680 (MaxDD −54,4 / −49,9 %);
3–5 Tage ist „nur Aufstieg gesperrt“ etwas besser (0,659 / 0,715 gegen 0,628 / 0,685), bleibt aber unter dem Bot mit 10 Tagen.
Ab 2004 liegt der Bot bei 10–20 Tagen bei CAGR und Sharpe vorn. Bei längerer Sperre hat die Yoshika-Variante also teils den etwas
kleineren MaxDD, kostet aber immer Rendite; bei der tatsächlich genutzten Sperre von 10 Tagen ist sie in allen Kennzahlen außer der Vola schlechter.
→ **Sperre in beide Richtungen bleibt.**

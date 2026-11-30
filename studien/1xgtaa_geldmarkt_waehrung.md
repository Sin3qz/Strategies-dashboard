# 1xGTAA: Geldmarkt-Baustein, Cash-Produkt und Signalwährung (Stand 30.11.2026, zur Besprechung)

Skripte: `studien/festlegung2911/viertrechnung/cashvar.py`, `hurdle.py`, `euro.py`, `euro_e.py`.
Methode: Entscheidungen mit dem unveränderten Bot-Code (`gtaa_botcore.compute_series`), Wertentwicklung mit `equity.simulate`
(echte Produkte in EUR, 0,1 % Kosten, Handel am Folgetag), 12/2014–11/2026. Um Zufall einzelner Parameterpunkte zu vermeiden,
zusätzlich als Mittel der Nachbarschaft SMA kurz 8/10/12 × lang 150/160/170. Signifikanz: gepaarter Block-Bootstrap (1.000 Ziehungen).

## Bestandsaufnahme

| Baustein | Signal (Währung) | gehaltenes Produkt | Risiko für einen Euro-Anleger |
|---|---|---|---|
| Nasdaq 100 | QQQ (USD) | iShares Nasdaq 100 UCITS (IE00B53SZB19) | US-Aktien + USD |
| EM Small Caps | EEMS (USD) | SPDR MSCI EM Small Cap (IE00B48X4842) | EM-Aktien + EM-Währungen |
| EMU Value | AW1T.DE (EUR), im Bot nach USD umgerechnet | Amundi MSCI EMU Value (LU1598690169) | Euro-Aktien, kein Wechselkurs |
| US-Treasury 7–10y | IEF (USD) | iShares $ Treasury 7–10y (IE00B1FZS798, ungesichert) | US-Anleihen + USD |
| Gold | GLD (USD) | Xetra-Gold (DE000A0S9GB0) | Gold in EUR (Goldpreis + USD) |
| Rohstoffe | DBC (USD) | WisdomTree Enhanced Commodity (IE00BYMLZY74) | Rohstoffe + USD |
| Geldmarkt | BIL (USD) | bisher USD-Geldmarkt XFFE (LU0321465469) | USD-Zins + USD |
| leere Plätze | – | Bot/Signalseite: XFFE · Performance-Seite: XEON | – (Unstimmigkeit) |

## Ergebnisse

**1. Cash-Produkt** (Signale USD, Hürde BIL):

| gehalten (Baustein / leere Plätze) | CAGR | Vola | Sharpe | Sortino |
|---|---|---|---|---|
| XFFE / XFFE (bisher Bot) | 15,62 % | 12,66 % | 1,158 | 1,658 |
| XFFE / XEON (bisher Performance-Seite) | 15,54 % | 12,43 % | 1,173 | 1,679 |
| **XEON / XEON** | 15,49 % | **12,32 %** | **1,179** | **1,686** |

**2. Geldmarkt-Hürde** (gehalten XEON): Signal BIL 1,179 · Signal XEON (EUR) 1,138 · Signal XEON in USD 1,163 · ohne Baustein 1,131.
Mit XEON als Signal wirkt die Hürde kaum (EUR-Zins 2015–2022 negativ; 12-M-Rendite seit 2012 nur an 38 % der Tage > 0;
Baustein an 1 % statt 6 % der Tage im Portfolio).

**3. Signalwährung** (Nachbarschaft, gehalten XEON):

| Variante | CAGR | Sharpe | Sortino | Phasen 14–17 / 18–20 / 21–23 / 24–26 |
|---|---|---|---|---|
| **A Signale USD, Hürde BIL** | 15,60 % | **1,190** | **1,702** | 1,04 / 0,75 / 1,44 / 1,78 |
| B Signale EUR, Hürde XEON | 14,00 % | 1,065 | 1,511 | 0,77 / 0,68 / 1,10 / 1,92 |
| C Signale EUR, ohne Hürde | 13,83 % | 1,051 | 1,491 | 0,77 / 0,68 / 1,10 / 1,79 |
| D Signale USD, ohne Hürde | 15,42 % | 1,176 | 1,681 | 1,04 / 0,87 / 1,36 / 1,78 |
| E Signale je Heimatwährung (EMU in EUR), Hürde BIL | 15,83 % | 1,094 | – | 0,80 / 0,99 / 1,22 / 1,77 |

Bootstrap: B − A −0,126 (z −1,5) · C − A −0,140 (z −1,8) · E − A −0,096 (z −0,9) · A − D +0,015 (z 0,5) · B − C +0,014 (z 0,7).
A ist bei allen 9 Nachbarn besser als B (1,17–1,21 gegen 1,00–1,11). E ändert die Allokation an 27 % der Tage.

## Entscheidung (Vorschlag) und Begründung

1. **Signale bleiben in USD** (auch EMU Value umgerechnet). Eine Währung für die ganze Rangliste ist methodisch konsistent; in EUR
   gerechnet steckt in jedem Trend derselbe Wechselkurs, die Signale werden verrauscht und ähnlicher. Daten: USD in allen Varianten
   am besten (z −0,9 bis −1,8 gegen die Alternativen, gleiche Richtung in beiden Hälften und bei allen Nachbarn).
2. **Geldmarkt-Baustein bleibt mit Signal BIL** in der Rangliste: Er ist die Hürde (Dual Momentum – ein Risiko-Baustein braucht mehr
   Momentum als T-Bills); die Hürde gehört in die Währung der Signale. Nutzen klein, aber in USD und EUR gleich gerichtet.
3. **Gehalten wird für Baustein und leere Plätze der EUR-Geldmarkt-ETF XEON** (LU0290358497): Cash ist für einen Euro-Anleger nur in
   Euro risikolos; der USD-Geldmarkt ist eine Dollar-Position (~9 % Wechselkurs-Vola p. a.), sein Mehrertrag seit 2014 kam aus der
   Euro-Schwäche. Beste Sharpe/Sortino, geringste Vola, ein einziges Cash-Produkt, behebt die Unstimmigkeit Signalseite ↔ Performance-Seite.
4. Keine Änderung an Regeln, Parametern oder Entscheidungen – nur das gehaltene Produkt (umgesetzt in den PRs
   1xgtaa-signalbot#11 und Strategies-dashboard#44, **noch nicht gemergt – erst nach Besprechung**).

**Grenzen:** nur 12 Jahre echte Produkte; kein Unterschied ist signifikant (z < 2); die Parameter (SMA10/160) wurden auf USD-Signalen
bestimmt, was USD-Signale leicht begünstigt (durch die Nachbarschafts-Mittelung abgeschwächt, A gewinnt bei allen 9 Nachbarn).

## Offene Punkte für die Besprechung

- Währungsgesicherte Produkte (z. B. EUR-hedged Nasdaq- oder Treasury-ETFs) für die Risiko-Bausteine: würde das USD-Risiko der
  Positionen entfernen; nicht getestet (kürzere Historie der Hedged-Klassen, Absicherungskosten ≈ Zinsdifferenz).
- XFFE-Kursreihe bei Yahoo hat Fehlkurse (Tagessprünge bis 16 %): mit XEON entfällt das Problem für die Performance-Seite.

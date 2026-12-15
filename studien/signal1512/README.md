# Anleihe-Signal TLT vs. IEF und Cash-Puffer (15.12.2026)

Ergebnisse: `studien/STUDIE.md`, Nachtrag 15.12.2026.

- `tips_cmp.py` – levTipsRegime: Teil A Bot-Kern (`levspybits.target_live` + `machine` aus levtipsregime-signalbot) auf Yahoo-Daten,
  Abgleich mit der Bot-Historie und heutiges Signal beider Varianten; Teil B Langzeit-Backtest 1988–2026.
- `gtaa_cmp.py` – levGTAA mit den aktuellen Parametern (SMA35 > SMA125..225, 1/3/6/12 + 3/6/12, 40/60, Vol-Target 55 %).
- `kz.py` – Kennzahlen und gepaarter Stationary-Block-Bootstrap (mittlere Blocklänge 63 Tage, 2.000 Ziehungen).
- `cashsim.py` – levTipsRegime: Gebühren aus dem Cash, Puffer-Varianten mit und ohne Cash-Wächter.
- `common.py` – Studien-Motor aus `festlegung2911` (Rohkurse `raw.pkl` aus `studien/lang1987/fetch.py` + `fetch2.py`,
  abgeschnitten am Schluss 14.12.2026 als `raw_1412.pkl`; die Pickles liegen nicht im Repo).

Lauf: `RAW_PKL=raw_1412.pkl python3 tips_cmp.py` (schreibt `tips_res.pkl`), danach `python3 gtaa_cmp.py`, `python3 cashsim.py`,
`python3 coolasym.py` und `python3 coolrob.py` (Cooldown nur in eine Richtung, Nachtrag 15.12.2026 (3)).

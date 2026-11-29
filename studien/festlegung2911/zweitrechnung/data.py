"""Zweite unabhaengige Nachrechnung: frische Yahoo-Daten (adjclose), eigener Aufbau."""
import os, numpy as np, pandas as pd
from yahooquery import Ticker

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'px.pkl')
TICKERS = ['^GSPC', '^SP500TR', '^IRX', '^TNX', 'TIP', 'VIPSX', 'TLT', 'VUSTX', 'IEF', 'VFITX',
           '^NDX', 'QQQ', 'EEMS', 'EEM', 'VEIEX', 'AW1T.DE', 'EURUSD=X', 'EZU', 'VEURX', 'GLD', 'GC=F', 'DBC', '^SPGSCI', 'BIL']

if __name__ == '__main__':
    frames = {}
    for t in TICKERS:
        for attempt in range(3):
            try:
                h = Ticker(t, asynchronous=False).history(period='max', interval='1d', adj_ohlc=False)
                h = h.reset_index()
                h['date'] = pd.to_datetime(h['date'].astype(str).str[:10])
                col = 'adjclose' if 'adjclose' in h and h['adjclose'].notna().any() else 'close'
                s = h.set_index('date')[col].astype(float).dropna()
                frames[t] = s[~s.index.duplicated(keep='last')].sort_index()
                break
            except Exception as e:
                print('Fehler', t, e)
        print(t, frames[t].index[0].date(), frames[t].index[-1].date(), len(frames[t]))
    pd.to_pickle(frames, OUT)

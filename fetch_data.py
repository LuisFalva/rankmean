# -*- coding: utf-8 -*-
"""
Descarga precios mensuales ajustados (dividendos y splits) de Alpha Vantage para
el mismo universo de data.xlsx y arma prices_av.csv (una columna por serie).

    export ALPHAVANTAGE_API_KEY=...   # o en el Llavero de macOS: alphavantage-api-key
    python fetch_data.py                     # baja lo que falta
    python fetch_data.py --max-age-days 20   # además, vuelve a bajar lo que tenga más de 20 días

El plan gratuito limita las consultas diarias: cada serie se guarda en cache/
y el script se puede volver a correr al día siguiente; solo pide lo que falta.
Los datos de Alpha Vantage no se suben al repo (ver .gitignore).
"""

import io
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request

import pandas as pd

# Columna de data.xlsx → símbolo en Alpha Vantage. Las acciones que no cotizan en EE. UU.
# se sustituyen por su ADR/OTC; el índice y los futuros, por el ETF equivalente.
SYMBOLS = {
    "MXWDU Index": "ACWX",        # MSCI ACWI ex USA → iShares MSCI ACWI ex U.S. ETF
    "HDB US Equity": "HDB", "NTES US Equity": "NTES", "BAP US EQUITY": "BAP",
    "NVO US Equity": "NVO", "ACN US Equity": "ACN", "6861 JT Equity": "KYCCF",
    "MELI US Equity": "MELI", "AIR FP Equity": "EADSY", "TSM US Equity": "TSM",
    "ASML US Equity": "ASML", "ABEV US EQUITY": "ABEV", "BAX US EQUITY": "BAX",
    "KER FP Equity": "PPRUY", "MC FP Equity": "LVMUY", "ADS GR Equity": "ADDYY",
    "NESN SW Equity": "NSRGY", "UBI FP Equity": "UBSFY", "ITUB US Equity": "ITUB",
    "BRFS US Equity": "BRFS", "CHKP US EQUITY": "CHKP", "AZN US Equity": "AZN",
    "BBD US Equity": "BBD", "UL US Equity": "UL",
    "PA1 COMB Comdty": "PALL",    # futuro de paladio → ETF
    "GC1 Comdty": "GLD",          # futuro de oro → ETF
    "BAYN GR Equity": "BAYRY", "DEO US Equity": "DEO", "DG FP Equity": "VCISY",
    "RIO US Equity": "RIO", "LRLCY US Equity": "LRLCY", "NVS US Equity": "NVS",
    "SNY US Equity": "SNY", "GSK US Equity": "GSK", "RY US Equity": "RY",
    "TTM US Equity": "TTM", "IBE SM Equity": "IBDRY", "SAP US Equity": "SAP",
    "BIDU US EQUITY": "BIDU", "EWL US EQUITY": "EWL", "EEM US EQUITY": "EEM",
    "BRK/B US Equity": "BRK-B", "CRH US EQUITY": "CRH", "VALE US Equity": "VALE",
    "EWM US EQUITY": "EWM", "EWS US EQUITY": "EWS", "EWH US EQUITY": "EWH",
    "EWZ US EQUITY": "EWZ", "EWA US EQUITY": "EWA", "TM US Equity": "TM",
    "EWN US EQUITY": "EWN", "EWC US EQUITY": "EWC", "SLV US EQUITY": "SLV",
    "EWY US EQUITY": "EWY", "EWG US EQUITY": "EWG", "EWQ US EQUITY": "EWQ",
    "EZA US EQUITY": "EZA", "VGK US EQUITY": "VGK", "ECH US EQUITY": "ECH",
    "EWT US Equity": "EWT", "SIEGY US Equity": "SIEGY", "SNE US Equity": "SONY",
    "EWJ US EQUITY": "EWJ", "EWU US EQUITY": "EWU", "EWI US EQUITY": "EWI",
    "TOT US Equity": "TTE", "EWP US EQUITY": "EWP", "HMC US Equity": "HMC",
    "SAN US Equity": "SAN", "TEVA US Equity": "TEVA", "MUFG US Equity": "MUFG",
}
# Series que no son precios: la tasa libre de riesgo para Sharpe y Sortino.
EXTRA = {"TREASURY_3M": {"function": "TREASURY_YIELD", "interval": "monthly", "maturity": "3month"}}
# Fuera del universo: acciones que no cotizan en EE. UU. y cuyo ADR fuera de bolsa (OTC) no
# reproduce la serie original. validate_data.py dio correlaciones de 0.51 a 0.93 contra
# Bloomberg (las que cotizan en EE. UU. dan 1.00). Bayer, Vinci e Iberdrola se excluyen
# por la misma sustitución, sin poder validarlas.
EXCLUDED = {
    "6861 JT Equity": "KYCCF", "AIR FP Equity": "EADSY", "KER FP Equity": "PPRUY", "MC FP Equity": "LVMUY",
    "ADS GR Equity": "ADDYY", "NESN SW Equity": "NSRGY", "UBI FP Equity": "UBSFY",
    "BAYN GR Equity": "BAYRY", "DG FP Equity": "VCISY", "IBE SM Equity": "IBDRY",
}
for _col in EXCLUDED:
    SYMBOLS.pop(_col, None)
CACHE = "cache"
OUT = "prices_av.csv"
PAUSE_S = 13  # el plan gratuito también limita las consultas por minuto


def api_key():
    key = os.environ.get("ALPHAVANTAGE_API_KEY")
    if key:
        return key
    try:
        return subprocess.check_output(
            ["security", "find-generic-password", "-s", "alphavantage-api-key", "-w"], text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        sys.exit("Falta ALPHAVANTAGE_API_KEY")


def fetch(symbol, key):
    params = EXTRA.get(symbol, {"function": "TIME_SERIES_MONTHLY_ADJUSTED", "symbol": symbol})
    q = urllib.parse.urlencode({**params, "datatype": "csv", "apikey": key})
    with urllib.request.urlopen("https://www.alphavantage.co/query?" + q, timeout=60) as r:
        return r.read().decode("utf-8")


def is_stale(path, max_age_days):
    if not os.path.exists(path):
        return True
    if max_age_days is None or os.path.getsize(path) == 0:  # vacío = sin datos en Alpha Vantage
        return False
    return time.time() - os.path.getmtime(path) > max_age_days * 86400


def main():
    os.makedirs(CACHE, exist_ok=True)
    max_age = int(sys.argv[sys.argv.index("--max-age-days") + 1]) if "--max-age-days" in sys.argv else None
    key = api_key()
    missing = []
    # Las más viejas primero: si se acaba el límite del día, mañana sigue donde se quedó.
    pending = [(c, s) for c, s in list(SYMBOLS.items()) + [(k, k) for k in EXTRA] if is_stale(os.path.join(CACHE, s + ".csv"), max_age)]
    pending.sort(key=lambda cs: os.path.getmtime(os.path.join(CACHE, cs[1] + ".csv")) if os.path.exists(os.path.join(CACHE, cs[1] + ".csv")) else 0)
    for col, sym in pending:
        path = os.path.join(CACHE, sym + ".csv")
        body = fetch(sym, key)
        if body.startswith("timestamp"):
            open(path, "w").write(body)
            print("ok", sym)
        elif "Invalid API call" in body:
            open(path, "w").write("")  # el símbolo no existe en Alpha Vantage: no reintentar
            print("sin datos", sym)
        else:  # límite de consultas u otro aviso: parar y reanudar después
            print("Alpha Vantage respondió:", body.replace(key, "***").strip()[:200])
            break
        time.sleep(PAUSE_S)

    missing += [k for k in EXTRA if is_stale(os.path.join(CACHE, k + ".csv"), max_age)]
    series = {}
    for col, sym in SYMBOLS.items():
        path = os.path.join(CACHE, sym + ".csv")
        if is_stale(path, max_age):
            missing.append(sym)
        elif os.path.getsize(path):
            df = pd.read_csv(path, parse_dates=["timestamp"], index_col="timestamp")
            series[col] = df["adjusted close"]
    if missing:
        print("faltan {} series; vuelve a correr el script más tarde: {}".format(len(missing), ", ".join(missing)))
        return
    prices = pd.DataFrame(series).sort_index()
    prices = prices[[c for c in SYMBOLS if c in prices]]
    prices.to_csv(OUT)
    print("escrito {}: {} meses, {} series".format(OUT, len(prices), prices.shape[1]))


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""
The investable universe: original study series name -> U.S. ticker.

The index and the futures in the original study are replaced by the equivalent ETF.
Non-U.S. listings whose over-the-counter ADR does not reproduce the original series
are excluded (see EXCLUDED and documentation/DATA.md).
"""

SYMBOLS = {
    "MXWDU Index": "ACWX",        # MSCI ACWI ex USA -> iShares MSCI ACWI ex U.S. ETF
    "HDB US Equity": "HDB", "NTES US Equity": "NTES", "BAP US EQUITY": "BAP",
    "NVO US Equity": "NVO", "ACN US Equity": "ACN", "6861 JT Equity": "KYCCF",
    "MELI US Equity": "MELI", "AIR FP Equity": "EADSY", "TSM US Equity": "TSM",
    "ASML US Equity": "ASML", "ABEV US EQUITY": "ABEV", "BAX US EQUITY": "BAX",
    "KER FP Equity": "PPRUY", "MC FP Equity": "LVMUY", "ADS GR Equity": "ADDYY",
    "NESN SW Equity": "NSRGY", "UBI FP Equity": "UBSFY", "ITUB US Equity": "ITUB",
    "BRFS US Equity": "BRFS", "CHKP US EQUITY": "CHKP", "AZN US Equity": "AZN",
    "BBD US Equity": "BBD", "UL US Equity": "UL",
    "PA1 COMB Comdty": "PALL",    # palladium future -> ETF
    "GC1 Comdty": "GLD",          # gold future -> ETF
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

# Left out of the universe: non-U.S. listings whose over-the-counter ADR does not reproduce
# the original series. validate_data.py found correlations of 0.51 to 0.93 against Bloomberg
# (U.S.-listed names score 1.00). Bayer, Vinci and Iberdrola are dropped for the same
# substitution, without data to validate them.
EXCLUDED = {
    "6861 JT Equity": "KYCCF", "AIR FP Equity": "EADSY", "KER FP Equity": "PPRUY", "MC FP Equity": "LVMUY",
    "ADS GR Equity": "ADDYY", "NESN SW Equity": "NSRGY", "UBI FP Equity": "UBSFY",
    "BAYN GR Equity": "BAYRY", "DG FP Equity": "VCISY", "IBE SM Equity": "IBDRY",
    # Primary vendor history does not match Bloomberg (correlation 0.86; zero-return and stale
    # months around the 2021 ticker change from TOT to TTE).
    "TOT US Equity": "TTE",
}
for _col in EXCLUDED:
    SYMBOLS.pop(_col, None)

BENCHMARK = "ACWX"

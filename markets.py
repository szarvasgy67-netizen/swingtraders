import requests
import pandas as pd
from io import StringIO

MARKETS = {
    "🇺🇸 USA (NYSE / NASDAQ)": {
        "currency": "USD",
        "fx_ticker": "USDHUF=X",
        "fallback_fx": 345.0,
        "benchmarks": ("SPY", "QQQ"),
        "watchlist": (
            "NVDA", "MSFT", "AMZN", "META", "GOOGL", "TSLA", "AMD", "AVGO",
            "MU", "PLTR", "CRM", "NFLX", "IREN", "OKLO", "ASTS", "RKLB", "VST", "SOFI"
        ),
        "top_tech": (
            "NVDA", "MSFT", "AAPL", "GOOGL", "AMZN", "META",
            "AVGO", "ORCL", "CRM", "AMD", "ADBE", "PLTR", "MU", "QCOM"
        ),
        "shock_universe": (
            "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA", "BRK-B", "LLY", "AVGO",
            "JPM", "V", "UNH", "XOM", "WMT", "MA", "PG", "HD", "COST", "NFLX",
            "ORCL", "CRM", "AMD", "ADBE", "PLTR", "QCOM", "INTC", "TXN", "CSCO", "IBM",
            "BAC", "WFC", "GS", "MS", "BLK", "C", "AXP", "PYPL", "SQ", "COIN",
            "JNJ", "ABBV", "MRK", "PFE", "TMO", "ABT", "AMGN", "GILD", "ISRG", "VRTX",
            "CVX", "COP", "SLB", "EOG", "OXY", "NEE", "DUK", "SO", "CEG", "VST",
            "DIS", "CMCSA", "T", "VZ", "TMUS", "NKE", "MCD", "SBUX", "LOW", "TGT",
            "CAT", "DE", "BA", "GE", "HON", "UNP", "UPS", "LMT", "RTX", "GD",
            "MU", "AMAT", "LRCX", "KLAC", "MRVL", "PANW", "CRWD", "SNOW", "DDOG", "NET",
            "UBER", "ABNB", "BKNG", "MAR", "RCL", "DAL", "UAL", "F", "GM", "RIVN"
        )
    },
    "🇪🇺 Európa (DAX / Euronext / SIX)": {
        "currency": "EUR",
        "fx_ticker": "EURHUF=X",
        "fallback_fx": 395.0,
        "benchmarks": ("^GDAXI", "^STOXX50E"),
        "watchlist": (
            "SAP.DE", "ASML.AS", "SIE.DE", "MC.PA", "AIR.PA", "RHM.DE",
            "IFX.DE", "ALV.DE", "DTE.DE", "OR.PA", "SU.PA", "TTE.PA"
        ),
        "top_tech": (
            "SAP.DE", "ASML.AS", "IFX.DE", "CAP.PA", "STMPA.PA",
            "DSY.PA", "NOKIA.HE", "ERIC-B.ST", "ADYEN.AS", "NEM.DE"
        ),
        "shock_universe": (
            "SAP.DE", "ASML.AS", "SIE.DE", "MC.PA", "AIR.PA", "RHM.DE", "IFX.DE", "ALV.DE",
            "DTE.DE", "OR.PA", "SU.PA", "TTE.PA", "SAN.PA", "BNP.PA", "AI.PA", "CS.PA",
            "BAS.DE", "BAYN.DE", "BMW.DE", "MBG.DE", "VOW3.DE", "ADS.DE", "MUV2.DE", "DBK.DE",
            "CBK.DE", "ENR.DE", "SHL.DE", "HEN3.DE", "BEI.DE", "MRK.DE", "ZAL.DE", "PUM.DE",
            "INGA.AS", "PHIA.AS", "HEIA.AS", "AD.AS", "PRX.AS", "UNA.AS", "SHEL.AS", "WKL.AS",
            "IBE.MC", "SAN.MC", "BBVA.MC", "ITX.MC", "TEF.MC", "ENI.MI", "ENEL.MI", "ISP.MI",
            "UCG.MI", "RACE.MI", "NOVO-B.CO", "ORSTED.CO", "VOLV-B.ST", "ATCO-A.ST", "SPOT", "ARM"
        )
    },
    "🇭🇺 Magyarország (BÉT - Budapest)": {
        "currency": "HUF",
        "fx_ticker": None,
        "fallback_fx": 1.0,
        "benchmarks": ("^BUX.BD",),
        "watchlist": (
            "OTP.BD", "MOL.BD", "RICHTER.BD", "MTELEKOM.BD", "OPUS.BD",
            "4IG.BD", "ANY.BD", "AUTOWALLIS.BD", "WABERERS.BD", "MASTERPLAST.BD"
        ),
        "top_tech": (
            "4IG.BD", "MTELEKOM.BD", "ANY.BD", "RICHTER.BD", "OTP.BD", "MOL.BD"
        ),
        "shock_universe": (
            "OTP.BD", "MOL.BD", "RICHTER.BD", "MTELEKOM.BD", "OPUS.BD",
            "4IG.BD", "ANY.BD", "AUTOWALLIS.BD", "WABERERS.BD", "MASTERPLAST.BD",
            "GRAPHISOFT.BD", "PANNERGY.BD", "CIGPANNONIA.BD", "AKKO.BD", "ALTEO.BD",
            "BIF.BD", "DELTA.BD", "DUNAHOUSE.BD", "NUTEX.BD", "RABA.BD"
        )
    },
    "🌏 Ázsia (Tokió / Hongkong / Tajvan)": {
        "currency": "USD / JPY / HKD",
        "fx_ticker": "USDHUF=X",
        "fallback_fx": 345.0,
        "benchmarks": ("^N225", "^HSI"),
        "watchlist": (
            "TSM", "BABA", "TCEHY", "SONY", "TM", "7203.T",
            "6758.T", "9984.T", "8035.T", "0700.HK", "9988.HK", "1810.HK"
        ),
        "top_tech": (
            "TSM", "BABA", "TCEHY", "SONY", "8035.T", "6857.T",
            "9984.T", "0700.HK", "9988.HK", "1810.HK", "JD", "BIDU"
        ),
        "shock_universe": (
            "TSM", "BABA", "TCEHY", "SONY", "TM", "JD", "BIDU", "PDD", "NIO", "XPEV",
            "LI", "NTES", "SE", "GRAB", "INFY", "HDB", "IBN", "KB", "SHG", "PKX",
            "7203.T", "6758.T", "9984.T", "8035.T", "6857.T", "8306.T", "8316.T", "9432.T",
            "6501.T", "6861.T", "4063.T", "7974.T", "8058.T", "8001.T", "4502.T", "4568.T",
            "0700.HK", "9988.HK", "1810.HK", "3690.HK", "1211.HK", "0941.HK", "0005.HK", "1299.HK",
            "2318.HK", "0388.HK", "9618.HK", "9888.HK", "2020.HK", "0981.HK", "0027.HK", "1928.HK"
        )
    }
}

def get_ticker_fx_pair(ticker, default_fx_ticker):
    """Meghatározza az adott részvény devizapárját a HUF átszámításhoz."""
    t = ticker.upper()
    if t.endswith(".BD"):
        return None, "HUF"
    if t.endswith(".T"):
        return "JPYHUF=X", "JPY"
    if t.endswith(".HK"):
        return "HKDHUF=X", "HKD"
    if t.endswith(".SW"):
        return "CHFHUF=X", "CHF"
    if t.endswith(".L"):
        return "GBPHUF=X", "GBP"
    if t.endswith(".ST"):
        return "SEKHUF=X", "SEK"
    if t.endswith(".CO"):
        return "DKKHUF=X", "DKK"
    if any(t.endswith(ext) for ext in (".DE", ".AS", ".PA", ".MC", ".MI", ".HE")):
        return "EURHUF=X", "EUR"
    if default_fx_ticker is None:
        return None, "HUF"
    return "USDHUF=X", "USD"

def fetch_sp500_all():
    """Lekéri a teljes S&P 500 listát a Wikipédiáról, hiba esetén a beépített listát adja."""
    try:
        url = "https://wikipedia.org"
        headers = {"User-Agent": "Mozilla/5.0"}
        resp = requests.get(url, headers=headers, timeout=10)
        tables = pd.read_html(StringIO(resp.text))
        return tuple(tables[0]["Symbol"].str.replace(".", "-", regex=False).tolist())
    except Exception:
        return MARKETS["🇺🇸 USA (NYSE / NASDAQ)"]["shock_universe"]

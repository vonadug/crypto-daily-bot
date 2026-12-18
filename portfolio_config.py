"""Private portfolio inputs are provided only through a repository Actions secret."""
import json
import math
import os

STOCKS = [
    ("ETF", "VUSA GBP", "VUSA.L"),
    ("ETF", "VUSA EUR", "VUSA.AS"),
    ("ETF", "VWCE", "VWCE.DE"),
    ("Quantum", "IONQ", "IONQ"),
    ("Quantum", "QBTS", "QBTS"),
    ("Quantum", "RGTI", "RGTI"),
    ("Growth", "Alphabet", "ABEA.DE"),
    ("Growth", "Apple", "AAPL"),
    ("Growth", "Amazon", "AMZ.DE"),
    ("Growth", "Meta", "FB2A.DE"),
    ("Growth", "Microsoft", "MSF.DE"),
    ("Growth", "Nvidia", "NVD.DE"),
    ("2026 Finds", "ASML", "ASML.AS"),
    ("2026 Finds", "Franklin Korea", "FLRK.L"),
    ("2026 Finds", "WisdomTree Quantum", "WQTM.DE"),
    ("IndustrialFuture", "Schneider Electric", "SU.PA"),
    ("IndustrialFuture", "Siemens", "SIE.DE"),
    ("IndustrialFuture", "ABB", "ABBN.SW"),
    ("IndustrialFuture", "Keyence", "KEE.F"),
]


def amount(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValueError
    if not math.isfinite(value) or value < 0:
        raise ValueError
    return value


try:
    snapshot = json.loads(os.environ["PORTFOLIO_INPUT_JSON"])
    AS_OF = snapshot["as_of"]
    STOCK_AS_OF = snapshot["stock_as_of"]
    CRYPTO_HOLDINGS = {
        ticker: amount(quantity)
        for ticker, quantity in snapshot["crypto"].items()
        if ticker in {"TRX", "SOL", "ADA", "ETH", "BNB", "DOGE", "BTC"}
    }
    UNVERIFIED_CRYPTO = tuple(
        ticker for ticker in snapshot.get("unverified_crypto", ())
        if ticker in {"TRX", "SOL", "ADA", "ETH", "BNB", "DOGE", "BTC"}
        and ticker not in CRYPTO_HOLDINGS
    )
    ROBUR_UNITS = amount(snapshot["robur"]["units"])
    ROBUR_VALUE_EUR = amount(snapshot["robur"]["value_eur"])
    ROBUR_COST_EUR = amount(snapshot["robur"]["cost_eur"])
    PENSIONS = [(name, amount(units), amount(nav), amount(value))
                for name, units, nav, value in snapshot["pensions"]]
    PENSION_VALUE_EUR = sum(row[3] for row in PENSIONS)
    CASH_KNOWN = snapshot["cash_eur"] is not None
    CASH_EUR = amount(snapshot["cash_eur"]) if CASH_KNOWN else 0
    GROUP_COST_EUR = {name: amount(cost)
                      for name, cost in snapshot["group_cost_eur"].items()}
    configured = snapshot["stocks"]
    if set(configured) != {ticker for _, _, ticker in STOCKS}:
        raise ValueError
    STOCK_POSITIONS = [(group, name, ticker, amount(configured[ticker]))
                       for group, name, ticker in STOCKS]
    if not CRYPTO_HOLDINGS or not sum(CRYPTO_HOLDINGS.values()) or not sum(configured.values()):
        raise ValueError
except (KeyError, TypeError, ValueError, AttributeError):
    raise SystemExit("Private portfolio configuration missing or invalid.") from None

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

# The workflow fetches one shared consistent snapshot before generating reports.
# The historical holdings snapshot is never rewritten or exposed here.
JOURNAL_APPLIED = False
ROBUR_COST_KNOWN = True

def _apply_journal(rows):
    global CRYPTO_HOLDINGS, STOCK_POSITIONS, GROUP_COST_EUR
    global ROBUR_UNITS, ROBUR_VALUE_EUR, ROBUR_COST_EUR, ROBUR_COST_KNOWN
    global PENSIONS, PENSION_VALUE_EUR, JOURNAL_APPLIED
    import re
    from journal_sync import validate
    validate(rows)
    if not rows:
        return
    by_ticker = {ticker: (group, name, qty) for group, name, ticker, qty in STOCK_POSITIONS}
    swedbank = {}
    unknown_stock_cost = set()
    for account, ticker, qty, cents, _ in rows:
        if account == "crypto":
            CRYPTO_HOLDINGS[ticker] = CRYPTO_HOLDINGS.get(ticker, 0) + qty
        elif account == "trading212":
            group, name, old = by_ticker[ticker]
            by_ticker[ticker] = (group, name, old + qty)
            if cents is None:
                unknown_stock_cost.add(group)
            elif group in GROUP_COST_EUR:
                GROUP_COST_EUR[group] += cents / 100
        elif ticker == "ROB-TECH":
            if ROBUR_UNITS <= 0:
                raise ValueError
            nav = ROBUR_VALUE_EUR / ROBUR_UNITS
            ROBUR_UNITS += qty
            ROBUR_VALUE_EUR = ROBUR_UNITS * nav
            if cents is None:
                ROBUR_COST_KNOWN = False
            else:
                ROBUR_COST_EUR += cents / 100
        else:
            swedbank[ticker] = swedbank.get(ticker, 0) + qty
    for group in unknown_stock_cost:
        GROUP_COST_EUR.pop(group, None)
    STOCK_POSITIONS = [(group, name, ticker, qty) for ticker,(group,name,qty) in by_ticker.items()]
    for ticker, added in swedbank.items():
        age = {"STAB55":r"55", "SAB50":r"50", "DIN18":r"18"}[ticker]
        matches = [i for i,(name,_,_,_) in enumerate(PENSIONS) if re.search(age,name)]
        if len(matches) != 1:
            raise ValueError
        i = matches[0]
        name, units, nav, old_value = PENSIONS[i]
        PENSIONS[i] = (name, units + added, nav, old_value + nav * added)
    PENSION_VALUE_EUR = sum(row[3] for row in PENSIONS)
    JOURNAL_APPLIED = True

if os.environ.get("INVEST_JOURNAL_REQUIRED") == "1":
    try:
        from pathlib import Path
        _apply_journal(json.loads((Path(os.environ["RUNNER_TEMP"]) / "investment-journal.json").read_text()))
    except (OSError, KeyError, ValueError, TypeError, AttributeError, IndexError):
        raise SystemExit("Private investment journal missing or invalid; report not sent.") from None

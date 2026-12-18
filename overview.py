import os
import time

import requests
from portfolio_config import (
    CRYPTO_HOLDINGS,
    ROBUR_VALUE_EUR,
    PENSION_VALUE_EUR,
    AS_OF,
    CASH_KNOWN,
    UNVERIFIED_CRYPTO,
    STOCK_POSITIONS,
    CASH_EUR,
)

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]


def fmt_eur(value):
    return f"{value:,.2f} €"


# =========================================================
# YAHOO FINANCE
# =========================================================

def get_chart(ticker):
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/"
        f"{ticker}?range=5d&interval=1d"
    )

    response = requests.get(
        url,
        headers={
            "User-Agent": "Mozilla/5.0"
        },
        timeout=30,
    )

    response.raise_for_status()

    data = response.json()

    result = data["chart"]["result"]

    if not result:
        raise RuntimeError(f"No Yahoo Finance data for {ticker}")

    meta = result[0]["meta"]

    price = meta["regularMarketPrice"]
    currency = meta.get("currency", "")

    return price, currency


def get_fx(ticker):
    price, _ = get_chart(ticker)
    return price


# =========================================================
# CRYPTO
# =========================================================

def get_crypto_value_eur():

    yahoo_tickers = {
        "TRX": "TRX-EUR",
        "SOL": "SOL-EUR",
        "ADA": "ADA-EUR",
        "ETH": "ETH-EUR",
        "BNB": "BNB-EUR",
        "DOGE": "DOGE-EUR",
        "BTC": "BTC-EUR",
    }

    total = 0

    print("Calculating crypto portfolio with Yahoo Finance...")

    for symbol, amount in CRYPTO_HOLDINGS.items():

        if symbol not in yahoo_tickers:
            raise RuntimeError(
                f"No Yahoo ticker configured for crypto: {symbol}"
            )

        ticker = yahoo_tickers[symbol]

        price, currency = get_chart(ticker)

        if currency != "EUR":
            raise RuntimeError(f"Unexpected quote currency for {ticker}.")
        total += amount * price

    return total


# =========================================================
# TRADING 212
# =========================================================

def to_eur(price, currency, ticker, eurusd, gbpeur, chfeur):

    if currency == "CHF":
        return price * chfeur

    if currency == "USD":
        return price / eurusd

    if currency == "GBP":
        return price * gbpeur

    if currency == "GBp":
        return (price / 100) * gbpeur

    if ticker.endswith(".L") and price > 1000:
        return (price / 100) * gbpeur

    if currency == "EUR":
        return price
    raise RuntimeError(f"Unsupported quote currency for {ticker}.")


def get_trading212_value_eur():

    print("Calculating Trading212 portfolio...")

    eurusd = get_fx("EURUSD=X")
    gbpeur = get_fx("GBPEUR=X")
    chfeur = get_fx("CHFEUR=X")

    total = CASH_EUR

    for (
        group,
        name,
        ticker,
        shares,
    ) in STOCK_POSITIONS:

        price, currency = get_chart(ticker)

        price_eur = to_eur(
            price,
            currency,
            ticker,
            eurusd,
            gbpeur,
            chfeur,
        )

        value = shares * price_eur

        total += value

    return total


# =========================================================
# CALCULATE PORTFOLIO
# =========================================================

crypto_value = get_crypto_value_eur()

robur_value = ROBUR_VALUE_EUR

trading212_value = get_trading212_value_eur()

total_net_worth = (
    crypto_value
    + robur_value
    + trading212_value
    + PENSION_VALUE_EUR
)


# =========================================================
# TELEGRAM MESSAGE
# =========================================================

message = "💎 Portfolio Overview\n\n"

message += f"🪙 Crypto: {fmt_eur(crypto_value)}\n"
message += f"📈 Robur: {fmt_eur(robur_value)} (snapshot {AS_OF})\n"
message += f"🛟 Swedbank pensions: {fmt_eur(PENSION_VALUE_EUR)} (snapshot {AS_OF})\n"
message += f"🏦 Trading212: {fmt_eur(trading212_value)}\n\n"

message += (
    f"💎 Tracked investments: "
    f"{fmt_eur(total_net_worth)}"
)


# =========================================================
# SEND TELEGRAM
# =========================================================

if not CASH_KNOWN:
    message += "\nTrading 212 cash not included (not confirmed)."
if UNVERIFIED_CRYPTO:
    message += "\nUnconfirmed crypto not included: " + ", ".join(UNVERIFIED_CRYPTO)


def send_telegram(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    for attempt in range(1, 4):
        try:
            response = requests.post(
                url,
                json={"chat_id": CHAT_ID, "text": text},
                timeout=(10, 30),
            )
        except requests.exceptions.SSLError:
            raise RuntimeError("Telegram TLS verification failed.") from None
        except requests.exceptions.ConnectionError:
            if attempt == 3:
                raise RuntimeError(
                    "Telegram connection failed after 3 attempts."
                ) from None
            delay = 2 ** attempt
            print(f"Telegram connection failed; retrying in {delay}s.", flush=True)
            time.sleep(delay)
            continue
        except requests.exceptions.RequestException:
            raise RuntimeError("Telegram request failed.") from None

        if not response.ok:
            raise RuntimeError(f"Telegram returned HTTP {response.status_code}.")
        return


send_telegram(message)
print("Telegram message sent successfully.")

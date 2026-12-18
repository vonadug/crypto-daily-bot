import os
import requests
from portfolio_config import STOCK_POSITIONS, CASH_EUR, CASH_KNOWN, GROUP_COST_EUR, STOCK_AS_OF

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]

POSITIONS = STOCK_POSITIONS

GROUPS = ["ETF", "Quantum", "Growth", "IndustrialFuture", "2026 Finds"]


def fmt_eur(value):
    return f"{value:+,.2f} €"


def fmt_eur_plain(value):
    return f"{value:,.2f} €"


def get_chart(ticker):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=5d&interval=1d"
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    r.raise_for_status()
    result = r.json()["chart"]["result"][0]
    meta = result["meta"]

    price = meta["regularMarketPrice"]
    prev_close = meta.get("chartPreviousClose", price)
    currency = meta.get("currency", "")

    return price, prev_close, currency


def get_fx(ticker):
    price, _, _ = get_chart(ticker)
    return price


eurusd = get_fx("EURUSD=X")
gbpeur = get_fx("GBPEUR=X")
chfeur = get_fx("CHFEUR=X")


def to_eur(price, currency, ticker):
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


rows = []
group_values = {}

total_value = CASH_EUR
total_daily = 0

for group, name, ticker, shares in POSITIONS:
    price, prev_close, currency = get_chart(ticker)

    price_eur = to_eur(price, currency, ticker)
    prev_eur = to_eur(prev_close, currency, ticker)

    value = shares * price_eur
    prev_value = shares * prev_eur
    daily_value = value - prev_value
    daily_pct = (daily_value / prev_value) * 100 if prev_value else 0

    group_values[group] = group_values.get(group, 0) + value

    total_value += value
    total_daily += daily_value

    rows.append({
        "group": group,
        "name": name,
        "ticker": ticker,
        "value": value,
        "daily_value": daily_value,
        "daily_pct": daily_pct,
    })

total_prev = total_value - total_daily
total_daily_pct = (total_daily / total_prev) * 100 if total_prev else 0

cost_complete = set(group_values).issubset(GROUP_COST_EUR)
total_cost = sum(GROUP_COST_EUR[g] for g in group_values) if cost_complete else 0
total_profit = total_value - CASH_EUR - total_cost
total_profit_pct = (total_profit / total_cost) * 100 if total_cost else 0

group_stats = {}

for group in group_values:
    g_value = group_values[group]
    g_cost = GROUP_COST_EUR.get(group)
    if g_cost is None:
        continue
    g_profit = g_value - g_cost
    g_profit_pct = (g_profit / g_cost * 100) if g_cost else 0

    group_stats[group] = {
        "profit": g_profit,
        "profit_pct": g_profit_pct,
    }

best = max(rows, key=lambda x: x["daily_value"])
weakest = min(rows, key=lambda x: x["daily_value"])
largest = max(rows, key=lambda x: x["value"])
largest_pct = (largest["value"] / total_value) * 100

total_emoji = "🟢" if total_daily >= 0 else "🔴"
profit_emoji = "🟢" if total_profit >= 0 else "🔴"

message = "📈 Trading212 Portfolio Daily\n\n"

message += f"Total Value: {fmt_eur_plain(total_value)}\n"
message += f"24h P/L: {total_emoji} {fmt_eur(total_daily)} ({total_daily_pct:+.2f}%)\n"

if cost_complete:
    message += f"Profit: {profit_emoji} {fmt_eur(total_profit)} ({total_profit_pct:+.2f}%)\n"
message += f"Holdings statement: {STOCK_AS_OF}\n"
message += "📈 Since Start\n\n"

for group in GROUPS:
    if group not in group_stats:
        continue

    g = group_stats[group]
    emoji = "🟢" if g["profit"] >= 0 else "🔴"
    group_weight = (group_values[group] / total_value) * 100

    message += (
        f"{emoji} {group}: "
        f"{fmt_eur(g['profit'])} "
        f"({g['profit_pct']:+.1f}%) | "
        f"{group_weight:.1f}%\n"
    )

message += "\n"

message += f"🚀 Best Performer: {best['name']} {fmt_eur(best['daily_value'])}\n"
message += f"🐢 Weakest Performer: {weakest['name']} {fmt_eur(weakest['daily_value'])}\n"
message += f"⚠️ Largest Position: {largest['name']} {largest_pct:.1f}%\n\n"

for group_name in GROUPS:
    group_rows = [r for r in rows if r["group"] == group_name]

    if not group_rows:
        continue

    if group_name == "ETF":
        message += "📊 ETF\n"
    elif group_name == "Quantum":
        message += "⚛️ Quantum\n"
    elif group_name == "Growth":
        message += "🚀 Growth\n"
    elif group_name == "2026 Finds":
        message += "🔎 2026 Finds\n"
    else:
        message += f"📌 {group_name}\n"

    for row in sorted(group_rows, key=lambda x: x["value"], reverse=True):
        emoji = "🟢" if row["daily_value"] >= 0 else "🔴"
        weight = (row["value"] / total_value) * 100

        message += (
            f"{emoji} {row['name']}: "
            f"{fmt_eur_plain(row['value'])} | "
            f"{fmt_eur(row['daily_value'])} | "
            f"{weight:.1f}%\n"
        )

    message += "\n"

message += "────────────────\n"
message += f"💶 Cash: {fmt_eur_plain(CASH_EUR)}\n" if CASH_KNOWN else "💶 Cash: not confirmed, excluded\n"
message += f"🏦 Total: {fmt_eur_plain(total_value)}"

response = requests.post(
    f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
    json={
        "chat_id": CHAT_ID,
        "text": message
    },
    timeout=20
)

if not response.ok:
    raise RuntimeError(f"Telegram returned HTTP {response.status_code}.")
print("Trading 212 message sent successfully.")

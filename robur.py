import os
import requests
from portfolio_config import ROBUR_UNITS, ROBUR_VALUE_EUR, ROBUR_COST_EUR, PENSIONS, PENSION_VALUE_EUR, AS_OF, ROBUR_COST_KNOWN, JOURNAL_APPLIED

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]

UNITS = ROBUR_UNITS
PURCHASE_VALUE = ROBUR_COST_EUR
current_value = ROBUR_VALUE_EUR
profit = current_value - PURCHASE_VALUE
profit_pct = (profit / PURCHASE_VALUE) * 100 if PURCHASE_VALUE else 0

profit_emoji = "🟢" if profit >= 0 else "🔴"

message = "📈 Robur Technology Daily\n\n"
message += f"Swedbank snapshot: {AS_OF} (not live)\n"
message += f"Units: {UNITS:.4f}\n"
message += f"Current Value: {current_value:,.2f} €\n\n"
if ROBUR_COST_KNOWN:
    message += f"Profit: {profit_emoji} {profit:+,.2f} € ({profit_pct:+.2f}%)"
else:
    message += "Profit unavailable: purchase cost missing."
if JOURNAL_APPLIED:
    message += "\nQuantities include the purchase journal; prices are from the snapshot."

message += "\n\n🛟 Swedbank pensions · same snapshot\n"
for name, _, _, value in PENSIONS:
    message += f"{name}: {value:,.2f} €\n"
message += f"Pension total: {PENSION_VALUE_EUR:,.2f} €"

response = requests.post(
    f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
    json={
        "chat_id": CHAT_ID,
        "text": message
    },
    timeout=30
)

if not response.ok:
    raise RuntimeError(f"Telegram returned HTTP {response.status_code}.")
print("Swedbank message sent successfully.")

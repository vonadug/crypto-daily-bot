"""Install the investment-only Telegram menu after the webhook key is approved."""
import hashlib
import hmac
import os
import re
import requests

WEBHOOK = "https://investment-telegram-menu.a-gudanovs.workers.dev/telegram"
MENU = [["📊 Обзор", "🪙 Крипта"], ["🏦 Swedbank", "📈 Trading 212"]]


def call(bot, method, **params):
    try:
        response = requests.post(f"https://api.telegram.org/bot{bot}/{method}",
                                 json=params, timeout=15)
        result = response.json()
        if response.ok and result.get("ok"):
            return result.get("result")
    except (requests.RequestException, ValueError):
        pass
    raise SystemExit(f"Telegram did not confirm {method}.") from None


def main():
    key = os.environ.get("INVEST_WEBHOOK_KEY", "")
    bot = os.environ.get("BOT_TOKEN", "")
    chat = os.environ.get("CHAT_ID", "")
    if not re.fullmatch(r"[a-f0-9]{64}", key) or not re.fullmatch(r"[1-9][0-9]{0,15}", chat) or not bot:
        raise SystemExit("Required private settings are missing or invalid.")
    mac = hmac.new(key.encode(), f"investments:{chat}".encode(), hashlib.sha256).hexdigest()
    header = f"{chat}_{mac}"
    try:
        response = requests.post(WEBHOOK, headers={"X-Telegram-Bot-Api-Secret-Token":header},
                                 json={"update_id":0}, timeout=15)
        verified = response.status_code == 200 and not response.content
    except requests.RequestException:
        verified = False
    if not verified:
        raise SystemExit("Worker did not confirm the signed preflight.")
    me = call(bot,"getMe")
    if not me.get("is_bot") or me.get("username","").casefold() == "dotcashai":
        raise SystemExit("Token is not for the standalone investment bot.")
    info = call(bot,"getWebhookInfo")
    if info.get("url") not in {"",WEBHOOK}:
        raise SystemExit("A different webhook is already registered; no changes made.")
    call(bot,"setWebhook",url=WEBHOOK,secret_token=header,allowed_updates=["message"],
         max_connections=1,drop_pending_updates=False)
    if call(bot,"getWebhookInfo").get("url") != WEBHOOK:
        raise SystemExit("The registered webhook did not match.")
    call(bot,"sendMessage",chat_id=int(chat),text="Какой отчёт открыть?",
         reply_markup={"keyboard":MENU,"resize_keyboard":True,"is_persistent":True})
    print("Investment bot webhook and menu confirmed.")


if __name__ == "__main__":
    main()

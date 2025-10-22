import os
import requests


BOT_SECRET = os.getenv("BOT_SECRET", "")
BOT_URL = os.getenv("BOT_PUSH_URL", "http://127.0.0.1:8000/api/bot/push/")

def send_telegram_message(user_id: int, text: str):
    try:
        requests.post(
            BOT_URL,
            json={"user_id": user_id, "text": text},
            headers={"X-Bot-Secret": BOT_SECRET},
            timeout=5,
        )
    except Exception as e:
        print("Telegram send failed:", e)

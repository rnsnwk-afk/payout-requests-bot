import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

@dataclass(frozen=True)
class Config:
    bot_token: str
    admin_ids: frozenset[int]
    admin_chat_id: int
    profit_chat_id: int
    currency: str
    database: str = "applications.sqlite3"
    profit_thread_id: int = 0

def load_config() -> Config:
    load_dotenv(BASE_DIR / ".env")
    required = ("BOT_TOKEN", "ADMIN_IDS", "ADMIN_CHAT_ID", "PROFIT_CHAT_ID", "PROFIT_THREAD_ID", "CURRENCY")
    missing = [key for key in required if not os.getenv(key, "").strip()]
    if missing:
        raise ValueError("Заполните в .env: " + ", ".join(missing))
    try:
        ids = frozenset(int(value.strip()) for value in os.environ["ADMIN_IDS"].split(",") if value.strip())
        admin_chat_id = int(os.environ["ADMIN_CHAT_ID"])
        profit_chat_id = int(os.environ["PROFIT_CHAT_ID"])
        profit_thread_id = int(os.environ["PROFIT_THREAD_ID"])
    except ValueError as error:
        raise ValueError("ADMIN_IDS, ADMIN_CHAT_ID, PROFIT_CHAT_ID и PROFIT_THREAD_ID должны содержать числовые ID") from error
    if not ids:
        raise ValueError("ADMIN_IDS должен содержать хотя бы один Telegram ID")
    if any(user_id <= 0 for user_id in ids) or admin_chat_id == 0 or profit_chat_id == 0:
        raise ValueError("Проверь Telegram ID в .env")
    if admin_chat_id not in ids:
        raise ValueError("ADMIN_CHAT_ID должен быть ID администратора из ADMIN_IDS: заявки отправляются только в личку")
    if profit_chat_id >= 0 or profit_thread_id <= 0 or profit_thread_id >= 2**31:
        raise ValueError("PROFIT_CHAT_ID должен быть ID группы, PROFIT_THREAD_ID — положительным ID темы «Профиты»")
    if admin_chat_id == profit_chat_id:
        raise ValueError("ADMIN_CHAT_ID и PROFIT_CHAT_ID должны быть разными чатами")
    token = os.environ["BOT_TOKEN"].strip()
    if token.endswith("replace_with_botfather_token"):
        raise ValueError("Замени пример BOT_TOKEN в .env на токен от BotFather")
    currency = os.environ["CURRENCY"].strip()
    if len(currency) > 20:
        raise ValueError("CURRENCY слишком длинная")
    database = Path(os.getenv("DATABASE", "applications.sqlite3").strip())
    if not database.is_absolute():
        database = BASE_DIR / database
    return Config(token, ids, admin_chat_id, profit_chat_id, currency, str(database.resolve()), profit_thread_id)

import os
from dotenv import load_dotenv

load_dotenv()

# Telegram bot (admin panel)
BOT_TOKEN = os.getenv("BOT_TOKEN", "")

# Telegram API (userbot)
API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")
PHONE = os.getenv("PHONE", "")

# OpenAI
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# Admin
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

# Database
DB_PATH = "bot.db"

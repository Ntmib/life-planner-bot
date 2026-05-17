import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "planner.db"

BOT_TOKEN = os.getenv("LIFE_PLANNER_BOT_TOKEN") or os.getenv("BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = "google/gemini-2.5-flash-lite"

MORNING_HOUR = 8
MORNING_MINUTE = 0
EVENING_HOUR = 21
EVENING_MINUTE = 0
TOP_TASKS_COUNT = 3
MAX_AUTO_APPROVE = 200

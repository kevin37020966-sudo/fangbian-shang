from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

APP_TITLE = "方便上｜高雄找廁所"
DEFAULT_CITY = "高雄市"
DEFAULT_LAT = 22.631386  # 高雄捷運美麗島站
DEFAULT_LNG = 120.301951

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "").strip()
REPORT_SALT = os.getenv("REPORT_SALT", "local-dev-salt").strip()
REPORT_COOLDOWN_MINUTES = int(os.getenv("REPORT_COOLDOWN_MINUTES", "10"))


def is_supabase_configured() -> bool:
    return bool(
        SUPABASE_URL
        and SUPABASE_KEY
        and "your-project-id" not in SUPABASE_URL
        and "your-supabase" not in SUPABASE_KEY
    )

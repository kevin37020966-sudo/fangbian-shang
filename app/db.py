from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

from supabase import Client, create_client

from app.config import SUPABASE_KEY, SUPABASE_URL, is_supabase_configured

# 尚未設定 Supabase 時使用的高雄市示範資料（座標皆為真實公開地標附近）
DEMO_TOILETS: list[dict[str, Any]] = [
    {
        "id": "demo-kh-001",
        "name": "高雄捷運美麗島站 公廁（付費區外）",
        "address": "高雄市新興區中山一路115號B1",
        "city": "高雄市",
        "district": "新興區",
        "lat": 22.631386,
        "lng": 120.301951,
        "grade": "特優級",
        "toilet_type": "交通場站",
        "is_accessible": True,
        "has_family": True,
        "is_gender_friendly": True,
        "is_24h": False,
        "seat_types": ["坐式", "蹲式"],
        "updated_at": datetime.now(timezone.utc).isoformat(),
    },
    {
        "id": "demo-kh-002",
        "name": "中央公園 生態池旁公廁",
        "address": "高雄市前金區中山一路與五福二路交叉口",
        "city": "高雄市",
        "district": "前金區",
        "lat": 22.623815,
        "lng": 120.300592,
        "grade": "優等級",
        "toilet_type": "公園",
        "is_accessible": True,
        "has_family": False,
        "is_gender_friendly": False,
        "is_24h": True,
        "seat_types": ["坐式", "蹲式"],
        "updated_at": datetime.now(timezone.utc).isoformat(),
    },
    {
        "id": "demo-kh-003",
        "name": "駁二藝術特區 大勇倉庫群公廁",
        "address": "高雄市鹽埕區大勇路1號",
        "city": "高雄市",
        "district": "鹽埕區",
        "lat": 22.620049,
        "lng": 120.281632,
        "grade": "特優級",
        "toilet_type": "觀光景點",
        "is_accessible": True,
        "has_family": True,
        "is_gender_friendly": True,
        "is_24h": None,
        "seat_types": None,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    },
    {
        "id": "demo-kh-004",
        "name": "六合夜市周邊 中山一路公園公廁",
        "address": "高雄市新興區六合二路與自立二路附近",
        "city": "高雄市",
        "district": "新興區",
        "lat": 22.632220,
        "lng": 120.299180,
        "grade": "普通級",
        "toilet_type": "商圈",
        "is_accessible": None,
        "has_family": None,
        "is_gender_friendly": None,
        "is_24h": True,
        "seat_types": ["蹲式"],
        "updated_at": datetime.now(timezone.utc).isoformat(),
    },
    {
        "id": "demo-kh-005",
        "name": "高雄捷運巨蛋站 公廁",
        "address": "高雄市左營區博愛二路777號",
        "city": "高雄市",
        "district": "左營區",
        "lat": 22.666647,
        "lng": 120.302521,
        "grade": "特優級",
        "toilet_type": "交通場站",
        "is_accessible": True,
        "has_family": True,
        "is_gender_friendly": True,
        "is_24h": False,
        "seat_types": ["坐式", "蹲式"],
        "updated_at": datetime.now(timezone.utc).isoformat(),
    },
    {
        "id": "demo-kh-006",
        "name": "衛武營都會公園 北湖公廁",
        "address": "高雄市鳳山區南京路449號",
        "city": "高雄市",
        "district": "鳳山區",
        "lat": 22.624485,
        "lng": 120.341315,
        "grade": "特優級",
        "toilet_type": "公園",
        "is_accessible": True,
        "has_family": True,
        "is_gender_friendly": None,
        "is_24h": True,
        "seat_types": ["坐式", "蹲式"],
        "updated_at": datetime.now(timezone.utc).isoformat(),
    },
]

DEMO_REPORTS: list[dict[str, Any]] = []


@lru_cache(maxsize=1)
def get_supabase_client() -> Client | None:
    if not is_supabase_configured():
        return None
    return create_client(SUPABASE_URL, SUPABASE_KEY)

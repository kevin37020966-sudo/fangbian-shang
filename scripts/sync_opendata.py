"""同步環境部／政府資料開放平臺「建檔公廁明細-高雄市」到 Supabase。

支援兩種模式：
1. 從環境變數或參數讀取 JSON/CSV URL：
   python scripts/sync_opendata.py --url "https://data.moenv.gov.tw/api/v2/..."
2. 從本地已下載的 JSON/CSV 檔案匯入：
   python scripts/sync_opendata.py --file scripts/data/kaohsiung_toilets.json
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()


def _parse_bool(value: Any) -> bool | None:
    if value is None:
        return None
    text = str(value).strip().lower()
    if text in ("", "null", "none", "未提供", "無資料"):
        return None
    if text in ("y", "yes", "true", "1", "是", "有"):
        return True
    if text in ("n", "no", "false", "0", "否", "無"):
        return False
    return None


def _parse_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        num = float(str(value).strip())
        return num if num != 0 else None
    except ValueError:
        return None


def _pick(row: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in row and row[key] not in (None, ""):
            return row[key]
    return None


def normalize_record(row: dict[str, Any]) -> dict[str, Any] | None:
    """將環境部／縣市公廁開放資料欄位正規化為 toilets 資料表格式。"""
    lat = _parse_float(_pick(row, "latitude", "Latitude", "lat", "緯度"))
    lng = _parse_float(_pick(row, "longitude", "Longitude", "lng", "lon", "經度"))
    if lat is None or lng is None:
        return None

    # 粗略過濾不在高雄範圍的異常座標
    if not (22.4 <= lat <= 23.5 and 120.1 <= lng <= 121.1):
        return None

    raw_id = _pick(row, "number", "Number", "toilet_id", "id", "公廁編號")
    name = str(_pick(row, "name", "Name", "公廁名稱") or "未命名公廁").strip()
    address = str(_pick(row, "address", "Address", "地址", "公廁地址") or "").strip()
    city = str(_pick(row, "county", "County", "city", "縣市名稱", "縣市") or "高雄市").strip()
    district = str(_pick(row, "town", "Town", "district", "鄉鎮市名稱", "行政區") or "").strip()

    if raw_id:
        toilet_id = str(raw_id).strip()
    else:
        toilet_id = f"kcg-{district}-{name}-{lat:.5f}-{lng:.5f}"

    toilet_type = _pick(row, "type", "Type", "type2", "公廁類別", "類別")
    grade = _pick(row, "grade", "Grade", "公廁級別", "等級")

    name_and_type = f"{name} {toilet_type or ''}"
    is_gender_friendly = _parse_bool(_pick(row, "gender_friendly", "性別友善廁所"))
    if is_gender_friendly is None and "性別友善" in name_and_type:
        is_gender_friendly = True

    is_accessible = _parse_bool(_pick(row, "accessible", "無障礙廁所"))
    if is_accessible is None and "無障礙" in name_and_type:
        is_accessible = True

    has_family = _parse_bool(_pick(row, "family", "親子廁所", "尿布台"))
    if has_family is None and ("親子" in name_and_type or "尿布" in name_and_type):
        has_family = True

    is_24h = _parse_bool(_pick(row, "is_24h", "open_24h", "24小時開放"))

    seat_types: list[str] = []
    if _parse_bool(_pick(row, "sitting", "坐式")) is True:
        seat_types.append("坐式")
    if _parse_bool(_pick(row, "squat", "蹲式")) is True:
        seat_types.append("蹲式")

    return {
        "id": toilet_id,
        "name": name,
        "address": address,
        "city": city,
        "district": district,
        "lat": lat,
        "lng": lng,
        "grade": str(grade).strip() if grade else None,
        "toilet_type": str(toilet_type).strip() if toilet_type else None,
        "is_accessible": is_accessible,
        "has_family": has_family,
        "is_gender_friendly": is_gender_friendly,
        "is_24h": is_24h,
        "seat_types": seat_types or None,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def load_rows_from_text(content: str, hint: str = "") -> list[dict[str, Any]]:
    stripped = content.lstrip("\ufeff \t\r\n")
    if hint.lower().endswith(".csv") or (not stripped.startswith(("[", "{")) and "," in stripped.splitlines()[0]):
        reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")))
        return list(reader)

    data = json.loads(stripped)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("records", "data", "result", "results"):
            if isinstance(data.get(key), list):
                return data[key]
    raise ValueError("無法辨識的 JSON 格式，預期為陣列或包含 records/data 欄位的物件。")


def main() -> int:
    parser = argparse.ArgumentParser(description="同步高雄市公廁開放資料至 Supabase")
    parser.add_argument("--url", default=os.getenv("MOENV_OPENDATA_URL", ""), help="開放資料 JSON/CSV URL")
    parser.add_argument("--file", default="", help="本地 JSON/CSV 檔案路徑")
    parser.add_argument("--dry-run", action="store_true", help="僅解析與統計，不寫入 Supabase")
    parser.add_argument("--batch-size", type=int, default=200, help="每批 upsert 筆數")
    args = parser.parse_args()

    if args.file:
        path = Path(args.file)
        if not path.exists():
            print(f"找不到檔案：{path}", file=sys.stderr)
            return 1
        rows = load_rows_from_text(path.read_text(encoding="utf-8"), hint=path.name)
    elif args.url:
        print(f"下載開放資料：{args.url}")
        resp = httpx.get(args.url, timeout=60.0, follow_redirects=True)
        resp.raise_for_status()
        rows = load_rows_from_text(resp.text, hint=args.url)
    else:
        print("請提供 --file 或 --url（或設定環境變數 MOENV_OPENDATA_URL）。", file=sys.stderr)
        return 1

    records: dict[str, dict[str, Any]] = {}
    for row in rows:
        normalized = normalize_record(row)
        if normalized:
            records[normalized["id"]] = normalized

    items = list(records.values())
    print(f"原始筆數：{len(rows)}，有效高雄公廁筆數：{len(items)}")

    if args.dry_run:
        if items:
            print("範例資料：", json.dumps(items[0], ensure_ascii=False, indent=2))
        return 0

    supabase_url = os.getenv("SUPABASE_URL", "").strip()
    supabase_key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY") or "").strip()
    if not supabase_url or not supabase_key:
        print("缺少 SUPABASE_URL 或 SUPABASE_SERVICE_ROLE_KEY 環境變數。", file=sys.stderr)
        return 1

    client = create_client(supabase_url, supabase_key)
    for start in range(0, len(items), args.batch_size):
        chunk = items[start : start + args.batch_size]
        client.table("toilets").upsert(chunk, on_conflict="id").execute()
        print(f"已同步 {min(start + len(chunk), len(items))} / {len(items)}")

    print("同步完成！")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

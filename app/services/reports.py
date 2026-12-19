from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any

from app.config import REPORT_SALT
from app.schemas import ReportSummary


def hash_reporter(ip: str, user_agent: str = "") -> str:
    """以雜湊方式識別回報來源，不儲存明文 IP。"""
    payload = f"{REPORT_SALT}:{ip}:{user_agent[:80]}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]


def _parse_dt(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def summarize_reports(reports: list[dict[str, Any]], max_age_hours: int = 72) -> ReportSummary:
    """彙整最近 N 小時內的匿名回報，讓過期狀態自動衰減。"""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
    recent: list[tuple[datetime, dict[str, Any]]] = []

    for r in reports:
        dt = _parse_dt(r.get("created_at"))
        if dt and dt >= cutoff:
            recent.append((dt, r))

    recent.sort(key=lambda pair: pair[0], reverse=True)

    scores: list[int] = []
    tissue_status: str | None = None
    tissue_at: str | None = None
    out_of_order = False
    out_of_order_at: str | None = None

    for dt, r in recent:
        category = r.get("category")
        value = str(r.get("value", "")).strip()
        if category == "cleanliness":
            try:
                num = int(value)
                if 1 <= num <= 5:
                    scores.append(num)
            except ValueError:
                pass
        elif category == "tissue" and tissue_status is None:
            if value in ("available", "empty"):
                tissue_status = value
                tissue_at = dt.isoformat()
        elif category == "out_of_order" and out_of_order_at is None:
            if value.lower() in ("true", "1", "yes"):
                out_of_order = True
                out_of_order_at = dt.isoformat()
            elif value.lower() in ("false", "0", "no"):
                out_of_order = False
                out_of_order_at = dt.isoformat()

    avg_score = round(sum(scores) / len(scores), 1) if scores else None
    return ReportSummary(
        recent_cleanliness_avg=avg_score,
        tissue_status=tissue_status,
        tissue_reported_at=tissue_at,
        out_of_order_alert=out_of_order,
        out_of_order_reported_at=out_of_order_at,
        total_recent_reports=len(recent),
    )

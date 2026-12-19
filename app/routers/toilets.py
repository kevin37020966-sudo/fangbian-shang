from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

from app.config import DEFAULT_LAT, DEFAULT_LNG, REPORT_COOLDOWN_MINUTES
from app.db import DEMO_REPORTS, DEMO_TOILETS, get_supabase_client
from app.schemas import (
    ReportCreate,
    ReportOut,
    ToiletDetailResponse,
    ToiletListResponse,
    ToiletOut,
)
from app.services.geo import bounding_box, haversine_m
from app.services.reports import hash_reporter, summarize_reports

router = APIRouter(prefix="/api", tags=["toilets"])


def _google_maps_url(lat: float, lng: float) -> str:
    return f"https://www.google.com/maps/dir/?api=1&destination={lat},{lng}"


def _matches_filters(
    row: dict[str, Any],
    *,
    accessible: bool,
    family: bool,
    gender_friendly: bool,
    open_24h: bool,
    seat: str | None,
    has_tissue: bool,
    summary_tissue: str | None,
) -> bool:
    if accessible and row.get("is_accessible") is not True:
        return False
    if family and row.get("has_family") is not True:
        return False
    if gender_friendly and row.get("is_gender_friendly") is not True:
        return False
    if open_24h and row.get("is_24h") is not True:
        return False
    if seat:
        seats = row.get("seat_types") or []
        if seat not in seats:
            return False
    if has_tissue and summary_tissue != "available":
        return False
    return True


def _to_toilet_out(
    row: dict[str, Any],
    origin_lat: float,
    origin_lng: float,
    reports: list[dict[str, Any]],
) -> ToiletOut:
    lat = float(row["lat"])
    lng = float(row["lng"])
    return ToiletOut(
        id=str(row["id"]),
        name=row["name"],
        address=row.get("address") or "",
        city=row.get("city") or "高雄市",
        district=row.get("district") or "",
        lat=lat,
        lng=lng,
        distance_m=int(round(haversine_m(origin_lat, origin_lng, lat, lng))),
        grade=row.get("grade"),
        toilet_type=row.get("toilet_type"),
        is_accessible=row.get("is_accessible"),
        has_family=row.get("has_family"),
        is_gender_friendly=row.get("is_gender_friendly"),
        is_24h=row.get("is_24h"),
        seat_types=row.get("seat_types"),
        google_maps_url=_google_maps_url(lat, lng),
        report_summary=summarize_reports(reports),
    )


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.get("/health")
def health_check() -> dict[str, Any]:
    return {
        "status": "ok",
        "data_mode": "supabase" if get_supabase_client() else "demo",
    }


@router.get("/toilets", response_model=ToiletListResponse)
def list_nearby_toilets(
    lat: float = Query(DEFAULT_LAT, ge=21.5, le=25.5),
    lng: float = Query(DEFAULT_LNG, ge=119.0, le=122.5),
    radius_m: int = Query(5000, ge=200, le=30000),
    limit: int = Query(30, ge=1, le=100),
    accessible: bool = Query(False),
    family: bool = Query(False),
    gender_friendly: bool = Query(False),
    open_24h: bool = Query(False),
    seat: str | None = Query(None, pattern="^(坐式|蹲式)$"),
    has_tissue: bool = Query(False),
) -> ToiletListResponse:
    client = get_supabase_client()
    min_lat, max_lat, min_lng, max_lng = bounding_box(lat, lng, radius_m)

    if client is None:
        raw_rows = [
            r
            for r in DEMO_TOILETS
            if min_lat <= r["lat"] <= max_lat and min_lng <= r["lng"] <= max_lng
        ]
        reports_by_toilet: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for rep in DEMO_REPORTS:
            reports_by_toilet[rep["toilet_id"]].append(rep)
        data_mode = "demo"
    else:
        resp = (
            client.table("toilets")
            .select("*")
            .gte("lat", min_lat)
            .lte("lat", max_lat)
            .gte("lng", min_lng)
            .lte("lng", max_lng)
            .limit(300)
            .execute()
        )
        raw_rows = resp.data or []
        toilet_ids = [str(r["id"]) for r in raw_rows]
        reports_by_toilet = defaultdict(list)
        if toilet_ids:
            cutoff_iso = (datetime.now(timezone.utc) - timedelta(hours=72)).isoformat()
            rep_resp = (
                client.table("reports")
                .select("id,toilet_id,category,value,note,created_at")
                .in_("toilet_id", toilet_ids)
                .gte("created_at", cutoff_iso)
                .order("created_at", desc=True)
                .limit(500)
                .execute()
            )
            for rep in rep_resp.data or []:
                reports_by_toilet[str(rep["toilet_id"])].append(rep)
        data_mode = "supabase"

    items: list[ToiletOut] = []
    for row in raw_rows:
        tid = str(row["id"])
        reps = reports_by_toilet.get(tid, [])
        item = _to_toilet_out(row, lat, lng, reps)
        if item.distance_m > radius_m:
            continue
        if not _matches_filters(
            row,
            accessible=accessible,
            family=family,
            gender_friendly=gender_friendly,
            open_24h=open_24h,
            seat=seat,
            has_tissue=has_tissue,
            summary_tissue=item.report_summary.tissue_status,
        ):
            continue
        items.append(item)

    items.sort(key=lambda t: t.distance_m)
    items = items[:limit]

    return ToiletListResponse(data_mode=data_mode, count=len(items), items=items)


@router.get("/toilets/{toilet_id}", response_model=ToiletDetailResponse)
def get_toilet_detail(
    toilet_id: str,
    lat: float = Query(DEFAULT_LAT, ge=21.5, le=25.5),
    lng: float = Query(DEFAULT_LNG, ge=119.0, le=122.5),
) -> ToiletDetailResponse:
    client = get_supabase_client()
    if client is None:
        row = next((r for r in DEMO_TOILETS if r["id"] == toilet_id), None)
        if not row:
            raise HTTPException(status_code=404, detail="找不到此公廁")
        reps = [r for r in DEMO_REPORTS if r["toilet_id"] == toilet_id]
        reps.sort(key=lambda r: r["created_at"], reverse=True)
        data_mode = "demo"
    else:
        resp = client.table("toilets").select("*").eq("id", toilet_id).limit(1).execute()
        if not resp.data:
            raise HTTPException(status_code=404, detail="找不到此公廁")
        row = resp.data[0]
        rep_resp = (
            client.table("reports")
            .select("id,toilet_id,category,value,note,created_at")
            .eq("toilet_id", toilet_id)
            .order("created_at", desc=True)
            .limit(20)
            .execute()
        )
        reps = rep_resp.data or []
        data_mode = "supabase"

    toilet_out = _to_toilet_out(row, lat, lng, reps)
    report_outs = [
        ReportOut(
            id=str(r["id"]),
            toilet_id=str(r["toilet_id"]),
            category=r["category"],
            value=str(r["value"]),
            note=r.get("note"),
            created_at=str(r["created_at"]),
        )
        for r in reps[:20]
    ]
    return ToiletDetailResponse(data_mode=data_mode, toilet=toilet_out, reports=report_outs)


@router.post("/toilets/{toilet_id}/reports", response_model=ReportOut, status_code=201)
def create_report(toilet_id: str, payload: ReportCreate, request: Request) -> ReportOut:
    ip = _client_ip(request)
    ua = request.headers.get("user-agent", "")
    reporter_hash = hash_reporter(ip, ua)
    cooldown_cutoff = datetime.now(timezone.utc) - timedelta(minutes=REPORT_COOLDOWN_MINUTES)

    note = payload.note.strip() if payload.note else None
    client = get_supabase_client()

    if client is None:
        if not any(r["id"] == toilet_id for r in DEMO_TOILETS):
            raise HTTPException(status_code=404, detail="找不到此公廁")
        for existing in DEMO_REPORTS:
            if (
                existing["toilet_id"] == toilet_id
                and existing["reporter_hash"] == reporter_hash
                and datetime.fromisoformat(existing["created_at"]) >= cooldown_cutoff
            ):
                raise HTTPException(
                    status_code=429,
                    detail=f"您剛回報過這間公廁，請 {REPORT_COOLDOWN_MINUTES} 分鐘後再試。",
                )
        new_report = {
            "id": str(uuid.uuid4()),
            "toilet_id": toilet_id,
            "category": payload.category,
            "value": payload.value,
            "note": note,
            "reporter_hash": reporter_hash,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        DEMO_REPORTS.insert(0, new_report)
        return ReportOut(**{k: new_report[k] for k in ReportOut.model_fields})

    # Supabase 正式模式
    exists = client.table("toilets").select("id").eq("id", toilet_id).limit(1).execute()
    if not exists.data:
        raise HTTPException(status_code=404, detail="找不到此公廁")

    recent = (
        client.table("reports")
        .select("id")
        .eq("toilet_id", toilet_id)
        .eq("reporter_hash", reporter_hash)
        .gte("created_at", cooldown_cutoff.isoformat())
        .limit(1)
        .execute()
    )
    if recent.data:
        raise HTTPException(
            status_code=429,
            detail=f"您剛回報過這間公廁，請 {REPORT_COOLDOWN_MINUTES} 分鐘後再試。",
        )

    inserted = (
        client.table("reports")
        .insert(
            {
                "toilet_id": toilet_id,
                "category": payload.category,
                "value": payload.value,
                "note": note,
                "reporter_hash": reporter_hash,
            }
        )
        .execute()
    )
    row = inserted.data[0]
    return ReportOut(
        id=str(row["id"]),
        toilet_id=str(row["toilet_id"]),
        category=row["category"],
        value=str(row["value"]),
        note=row.get("note"),
        created_at=str(row["created_at"]),
    )

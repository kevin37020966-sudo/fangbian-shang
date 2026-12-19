from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ReportCategory = Literal["cleanliness", "tissue", "out_of_order", "tag_suggestion"]


class ReportCreate(BaseModel):
    category: ReportCategory
    value: str = Field(..., min_length=1, max_length=40)
    note: str | None = Field(default=None, max_length=120)


class ReportOut(BaseModel):
    id: str
    toilet_id: str
    category: str
    value: str
    note: str | None = None
    created_at: str


class ReportSummary(BaseModel):
    recent_cleanliness_avg: float | None = None
    tissue_status: str | None = None
    tissue_reported_at: str | None = None
    out_of_order_alert: bool = False
    out_of_order_reported_at: str | None = None
    total_recent_reports: int = 0


class ToiletOut(BaseModel):
    id: str
    name: str
    address: str
    city: str
    district: str
    lat: float
    lng: float
    distance_m: int
    grade: str | None = None
    toilet_type: str | None = None
    is_accessible: bool | None = None
    has_family: bool | None = None
    is_gender_friendly: bool | None = None
    is_24h: bool | None = None
    seat_types: list[str] | None = None
    google_maps_url: str
    report_summary: ReportSummary


class ToiletListResponse(BaseModel):
    data_mode: Literal["supabase", "demo"]
    count: int
    items: list[ToiletOut]


class ToiletDetailResponse(BaseModel):
    data_mode: Literal["supabase", "demo"]
    toilet: ToiletOut
    reports: list[ReportOut]

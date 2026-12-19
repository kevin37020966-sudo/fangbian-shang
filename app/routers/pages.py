from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.config import APP_TITLE, BASE_DIR, DEFAULT_LAT, DEFAULT_LNG, is_supabase_configured

router = APIRouter(tags=["pages"])
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


@router.get("/", response_class=HTMLResponse)
def index_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "app_title": APP_TITLE,
            "default_lat": DEFAULT_LAT,
            "default_lng": DEFAULT_LNG,
            "data_mode": "supabase" if is_supabase_configured() else "demo",
        },
    )

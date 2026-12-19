from __future__ import annotations

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import APP_TITLE, BASE_DIR
from app.routers.pages import router as pages_router
from app.routers.toilets import router as toilets_router

app = FastAPI(
    title=APP_TITLE,
    description="高雄市找廁所 Web App：整合環境部公廁開放資料與匿名即時回報。",
    version="0.1.0",
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
app.include_router(pages_router)
app.include_router(toilets_router)

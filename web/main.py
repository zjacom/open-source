"""
Open Source Project Analysis - 통합 FastAPI 앱
프론트엔드와 백엔드를 하나의 앱으로 제공
"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
import logging
import sys
from pathlib import Path

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Open Source Web", version="1.0.0")

# CORS 설정
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 프로덕션에서는 특정 도메인으로 제한
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 정적 파일 및 템플릿 설정
WEB_DIR = Path(__file__).parent
STATIC_DIR = WEB_DIR / "static"
TEMPLATES_DIR = WEB_DIR / "templates"

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# 라우터 등록 (대시보드 API)
from routers import dashboard
app.include_router(dashboard.router)


@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    """대시보드 메인 페이지"""
    return templates.TemplateResponse("dashboard.html", {"request": request})


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(request: Request):
    """대시보드 페이지 (별칭)"""
    return templates.TemplateResponse("dashboard.html", {"request": request})


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    """Favicon 제공"""
    favicon_path = STATIC_DIR / "favicon.ico"
    if not favicon_path.exists():
        return Response(status_code=404)
    return FileResponse(
        favicon_path,
        media_type="image/x-icon",
        headers={"Cache-Control": "public, max-age=31536000"}
    )


@app.get("/health")
async def health():
    return {"status": "healthy"}

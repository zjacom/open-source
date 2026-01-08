"""
Collector API 서버 - GitHub 이슈 수집 및 분석 전용 FastAPI 앱
GitHub API를 통해 이슈/댓글을 가져와 MinIO와 DB에 저장하고, Ollama로 분석합니다.
"""
from fastapi import FastAPI, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import logging
import sys

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Open Source Issue Collector API", version="1.0.0")

# CORS 설정: 웹 프론트엔드에서 호출할 수 있도록 허용
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 필요시 특정 도메인으로 제한 가능
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CrawlRequest(BaseModel):
    project_url: str
    email: Optional[str] = None  # 향후 알림용으로 남겨둠 (현재는 사용 안 함)


class CrawlResponse(BaseModel):
    message: str
    project_url: str


class AnalyzeRequest(BaseModel):
    project_name: str


class AnalyzeResponse(BaseModel):
    message: str
    project_name: str


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "collector"}


async def run_collecting(url: str):
    """
    GitHub 이슈 수집 작업을 비동기로 처리하는 함수입니다.
    fetch_all_issues 모듈의 GitHub API 기반 수집 로직을 사용합니다.

    Args:
        url: GitHub 저장소 URL
    """
    try:
        from core import fetch_all_issues

        logger.info(f"[collector] 수집 시작: {url}")
        project_name = fetch_all_issues.main(url)
        logger.info(f"[collector] 수집 완료: project_name={project_name}")
    except Exception as e:
        logger.error(f"[collector] 작업 중 에러 발생: {str(e)}", exc_info=True)


@app.post("/api/collect", response_model=CrawlResponse)
async def collect_project(request: CrawlRequest, background_tasks: BackgroundTasks):
    """
    특정 GitHub 저장소의 이슈를 수집하는 엔드포인트입니다.
    응답은 즉시 반환하고, 실제 수집 작업은 백그라운드에서 실행됩니다.
    """
    project_url = request.project_url

    logger.info(f"[collector] API 호출 받음: {project_url}")

    # 백그라운드 작업으로 수집 작업 추가
    background_tasks.add_task(run_collecting, project_url)

    message = f"이슈 수집 작업이 백그라운드에서 시작되었습니다: '{project_url}'"

    return CrawlResponse(
        message=message,
        project_url=project_url,
    )


async def run_analysis(project_name: str):
    """
    Ollama를 사용하여 해당 프로젝트의 txt 이슈를 분석하는 함수입니다.
    run_llama_model 모듈의 분석 로직을 사용합니다.

    Args:
        project_name: 프로젝트 이름
    """
    try:
        from core import run_llama_model

        logger.info(f"[collector] 분석 시작: project={project_name}")
        run_llama_model.main(project_name)
        logger.info(f"[collector] 분석 완료: project={project_name}")
    except Exception as e:
        logger.error(f"[collector] 분석 중 에러 발생: {str(e)}", exc_info=True)


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_project(
    request: AnalyzeRequest, background_tasks: BackgroundTasks
):
    """
    이미 크롤링된 txt 이슈 파일을 Ollama로 분석하는 엔드포인트입니다.
    응답은 즉시 반환하고, 실제 분석 작업은 백그라운드에서 실행됩니다.
    """
    project_name = request.project_name

    logger.info(f"[collector] 분석 API 호출 받음: project={project_name}")

    # 백그라운드 작업으로 분석 추가
    background_tasks.add_task(run_analysis, project_name)

    message = f"분석 작업이 백그라운드에서 시작되었습니다: '{project_name}'"

    return AnalyzeResponse(
        message=message,
        project_name=project_name,
    )



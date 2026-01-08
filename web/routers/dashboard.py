"""
대시보드 관련 API 라우터
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List
from pydantic import BaseModel
from sqlalchemy import text
import pandas as pd
import sys
from pathlib import Path
# 상위 디렉토리의 database 모듈 import
sys.path.insert(0, str(Path(__file__).parent.parent))
from database import get_db_engine
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


class IssueResponse(BaseModel):
    id: int
    issue_number: Optional[str]
    issue_title: Optional[str]
    issue_url: Optional[str]
    contribution_suitability: Optional[str]
    technical_difficulty: Optional[str]
    issue_summary: Optional[str]
    issue_cause: Optional[str]
    project_name: Optional[str]
    model_name: Optional[str]
    created_at: Optional[str]
    updated_at: Optional[str]
    deleted_at: Optional[str]
    is_invalid: Optional[bool]


class IssuesListResponse(BaseModel):
    issues: List[IssueResponse]
    total: int
    page: int
    per_page: int
    total_pages: int


class UpdateInvalidRequest(BaseModel):
    is_invalid: bool


@router.get("/issues", response_model=IssuesListResponse)
async def get_issues(
    project_name: Optional[str] = Query(None, description="프로젝트 이름 필터"),
    contribution_suitability: Optional[str] = Query(None, description="기여 적합성 필터"),
    technical_difficulty: Optional[str] = Query(None, description="이슈 난이도 필터"),
    page: int = Query(1, ge=1, description="페이지 번호"),
    per_page: int = Query(10, ge=1, le=100, description="페이지당 항목 수")
):
    """이슈 목록을 조회합니다 (필터링 및 페이징 지원)"""
    try:
        engine = get_db_engine()
        
        # 기본 쿼리
        base_query = """
        SELECT 
            id,
            issue_number,
            issue_title,
            issue_url,
            contribution_suitability,
            technical_difficulty,
            issue_summary,
            issue_cause,
            project_name,
            model_name,
            created_at,
            updated_at,
            deleted_at,
            is_invalid
        FROM issue_analysis
        WHERE deleted_at IS NULL
          AND (is_invalid IS NULL OR is_invalid = FALSE)
        """
        
        # 필터 조건 추가
        conditions = []
        params = {}
        
        if project_name:
            conditions.append("project_name = :project_name")
            params["project_name"] = project_name
        
        if contribution_suitability:
            conditions.append("contribution_suitability = :contribution_suitability")
            params["contribution_suitability"] = contribution_suitability
        
        if technical_difficulty:
            conditions.append("technical_difficulty = :technical_difficulty")
            params["technical_difficulty"] = technical_difficulty
        
        if conditions:
            query = base_query + " AND " + " AND ".join(conditions)
        else:
            query = base_query
        
        query += " ORDER BY created_at DESC"
        
        # 전체 데이터 로드
        df = pd.read_sql(text(query), engine, params=params)
        total = len(df)
        
        # 페이징 처리
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        page_df = df.iloc[start_idx:end_idx]
        
        # 데이터프레임을 딕셔너리 리스트로 변환
        issues = []
        for _, row in page_df.iterrows():
            issues.append(IssueResponse(
                id=int(row['id']) if pd.notna(row['id']) else 0,
                issue_number=str(row['issue_number']) if pd.notna(row['issue_number']) else None,
                issue_title=str(row['issue_title']) if pd.notna(row['issue_title']) else None,
                issue_url=str(row['issue_url']) if pd.notna(row['issue_url']) else None,
                contribution_suitability=str(row['contribution_suitability']) if pd.notna(row['contribution_suitability']) else None,
                technical_difficulty=str(row['technical_difficulty']) if pd.notna(row['technical_difficulty']) else None,
                issue_summary=str(row['issue_summary']) if pd.notna(row['issue_summary']) else None,
                issue_cause=str(row['issue_cause']) if pd.notna(row['issue_cause']) else None,
                project_name=str(row['project_name']) if pd.notna(row['project_name']) else None,
                model_name=str(row['model_name']) if pd.notna(row['model_name']) else None,
                created_at=str(row['created_at']) if pd.notna(row['created_at']) else None,
                updated_at=str(row['updated_at']) if pd.notna(row['updated_at']) else None,
                deleted_at=str(row['deleted_at']) if pd.notna(row['deleted_at']) else None,
                is_invalid=bool(row['is_invalid']) if pd.notna(row['is_invalid']) else False
            ))
        
        total_pages = (total - 1) // per_page + 1 if total > 0 else 1
        
        return IssuesListResponse(
            issues=issues,
            total=total,
            page=page,
            per_page=per_page,
            total_pages=total_pages
        )
    except Exception as e:
        logger.error(f"이슈 조회 오류: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"이슈 조회 중 오류가 발생했습니다: {str(e)}")


@router.get("/projects", response_model=List[str])
async def get_projects():
    """프로젝트 목록을 조회합니다"""
    try:
        engine = get_db_engine()
        query = """
        SELECT DISTINCT project_name
        FROM issue_analysis
        WHERE deleted_at IS NULL AND project_name IS NOT NULL
        ORDER BY project_name
        """
        df = pd.read_sql(text(query), engine)
        return df['project_name'].tolist()
    except Exception as e:
        logger.error(f"프로젝트 목록 조회 오류: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"프로젝트 목록 조회 중 오류가 발생했습니다: {str(e)}")


@router.get("/filter-options")
async def get_filter_options(project_name: Optional[str] = Query(None)):
    """필터 옵션을 조회합니다"""
    try:
        engine = get_db_engine()
        
        base_query = """
        SELECT DISTINCT contribution_suitability, technical_difficulty
        FROM issue_analysis
        WHERE deleted_at IS NULL
        """
        
        params = {}
        if project_name:
            base_query += " AND project_name = :project_name"
            params["project_name"] = project_name
        
        df = pd.read_sql(text(base_query), engine, params=params)
        
        contribution_options = sorted(df['contribution_suitability'].dropna().unique().tolist())
        difficulty_options = sorted(df['technical_difficulty'].dropna().unique().tolist())
        
        return {
            "contribution_suitability": contribution_options,
            "technical_difficulty": difficulty_options
        }
    except Exception as e:
        logger.error(f"필터 옵션 조회 오류: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"필터 옵션 조회 중 오류가 발생했습니다: {str(e)}")


@router.get("/issues/{issue_id}", response_model=IssueResponse)
async def get_issue(issue_id: int):
    """특정 이슈를 조회합니다"""
    try:
        engine = get_db_engine()
        query = """
        SELECT 
            id,
            issue_number,
            issue_title,
            issue_url,
            contribution_suitability,
            technical_difficulty,
            issue_summary,
            issue_cause,
            project_name,
            model_name,
            created_at,
            updated_at,
            deleted_at,
            is_invalid
        FROM issue_analysis
        WHERE id = :issue_id AND deleted_at IS NULL
        """
        df = pd.read_sql(text(query), engine, params={"issue_id": issue_id})
        
        if df.empty:
            raise HTTPException(status_code=404, detail="이슈를 찾을 수 없습니다")
        
        row = df.iloc[0]
        return IssueResponse(
            id=int(row['id']) if pd.notna(row['id']) else 0,
            issue_number=str(row['issue_number']) if pd.notna(row['issue_number']) else None,
            issue_title=str(row['issue_title']) if pd.notna(row['issue_title']) else None,
            issue_url=str(row['issue_url']) if pd.notna(row['issue_url']) else None,
            contribution_suitability=str(row['contribution_suitability']) if pd.notna(row['contribution_suitability']) else None,
            technical_difficulty=str(row['technical_difficulty']) if pd.notna(row['technical_difficulty']) else None,
            issue_summary=str(row['issue_summary']) if pd.notna(row['issue_summary']) else None,
            issue_cause=str(row['issue_cause']) if pd.notna(row['issue_cause']) else None,
            project_name=str(row['project_name']) if pd.notna(row['project_name']) else None,
            model_name=str(row['model_name']) if pd.notna(row['model_name']) else None,
            created_at=str(row['created_at']) if pd.notna(row['created_at']) else None,
            updated_at=str(row['updated_at']) if pd.notna(row['updated_at']) else None,
            deleted_at=str(row['deleted_at']) if pd.notna(row['deleted_at']) else None,
            is_invalid=bool(row['is_invalid']) if pd.notna(row['is_invalid']) else False
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"이슈 조회 오류: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"이슈 조회 중 오류가 발생했습니다: {str(e)}")


@router.patch("/issues/{issue_id}/invalid")
async def update_issue_invalid(issue_id: int, request: UpdateInvalidRequest):
    """이슈의 is_invalid 필드를 업데이트합니다"""
    try:
        engine = get_db_engine()
        with engine.begin() as conn:
            update_query = text("""
                UPDATE issue_analysis
                SET is_invalid = :is_invalid
                WHERE id = :issue_id AND deleted_at IS NULL
            """)
            result = conn.execute(update_query, {
                "is_invalid": request.is_invalid,
                "issue_id": issue_id
            })
            
            if result.rowcount == 0:
                raise HTTPException(status_code=404, detail="이슈를 찾을 수 없습니다")
        
        return {"message": "업데이트 완료", "issue_id": issue_id, "is_invalid": request.is_invalid}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"이슈 업데이트 오류: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"이슈 업데이트 중 오류가 발생했습니다: {str(e)}")


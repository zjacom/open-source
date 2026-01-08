import logging
import os
import io
import re
from typing import Optional

import requests
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from minio import Minio
from minio.error import S3Error

logger = logging.getLogger(__name__)

# ==================== 환경 설정 ====================
# 데이터베이스 연결 설정 (.env 파일에서 로드)
DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "database": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
}

# MinIO 설정 (.env 파일에서 로드)
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY")
MINIO_BUCKET_NAME = os.getenv("MINIO_BUCKET_NAME")

# GitHub API 설정 (.env 파일에서 로드)
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")


# ==================== MinIO 함수 ====================
def get_minio_client() -> Minio:
    """
    MinIO 클라이언트를 생성하고 반환합니다.
    """
    try:
        client = Minio(
            MINIO_ENDPOINT,
            access_key=MINIO_ACCESS_KEY,
            secret_key=MINIO_SECRET_KEY,
            secure=True,
        )
        # 버킷 존재 확인, 없으면 생성
        if not client.bucket_exists(MINIO_BUCKET_NAME):
            client.make_bucket(MINIO_BUCKET_NAME)
            logger.info(f"MinIO 버킷 생성: {MINIO_BUCKET_NAME}")
        return client
    except Exception as e:
        logger.error(f"MinIO 클라이언트 생성 실패: {str(e)}")
        return None


def upload_to_minio(object_name: str, content: str) -> bool:
    """
    MinIO에 파일을 업로드합니다.
    """
    client = get_minio_client()
    if client is None:
        return False

    try:
        content_bytes = content.encode("utf-8")
        content_stream = io.BytesIO(content_bytes)
        client.put_object(
            MINIO_BUCKET_NAME,
            object_name,
            content_stream,
            length=len(content_bytes),
            content_type="text/plain; charset=utf-8",
        )
        logger.debug(f"MinIO 업로드 성공: {object_name}")
        return True
    except S3Error as e:
        logger.error(f"MinIO 업로드 실패: {object_name}, 오류: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"MinIO 업로드 실패: {object_name}, 오류: {str(e)}")
        return False


# ==================== 데이터베이스 함수 ====================
def get_pgsql_connection(
    host: str = None,
    port: int = None,
    dbname: str = None,
    user: str = None,
    password: str = None,
):
    """
    SQLAlchemy를 사용하여 PostgreSQL 데이터베이스에 연결하고 엔진 객체를 반환합니다.
    """
    config_host = host if host else DB_CONFIG["host"]
    config_port = port if port else DB_CONFIG["port"]
    config_dbname = dbname if dbname else DB_CONFIG["database"]
    config_user = user if user else DB_CONFIG["user"]
    config_password = password if password else DB_CONFIG["password"]

    try:
        conn_str = (
            f"postgresql://{config_user}:{config_password}"
            f"@{config_host}:{config_port}/{config_dbname}"
        )
        engine = create_engine(conn_str)
        # 연결 테스트
        with engine.connect() as conn:
            logger.info("PostgreSQL 연결 성공 (SQLAlchemy)")
        return engine
    except SQLAlchemyError as e:
        logger.error(f"PostgreSQL 연결 실패 (SQLAlchemy): {e}")
        return None


def update_project_status(project_name: str, status: str):
    """
    프로젝트 상태를 업데이트합니다. (UPSERT)
    레코드가 없으면 삽입하고, 있으면 업데이트합니다.
    
    Args:
        project_name: 프로젝트 이름
        status: 상태 값 (RUNNING, DONE, FAILED)
    """
    engine = get_pgsql_connection()
    
    if engine is None:
        logger.error("데이터베이스 연결 실패")
        return
    
    try:
        with engine.begin() as conn:
            upsert_query = text("""
                INSERT INTO project_status (project_name, issue_fetched)
                VALUES (:project_name, :status)
                ON CONFLICT (project_name) 
                DO UPDATE SET issue_fetched = :status
            """)
            conn.execute(upsert_query, {"project_name": project_name, "status": status})
            logger.info(f"프로젝트 상태 업데이트 완료: {project_name} -> {status}")
    except Exception as e:
        logger.error(f"프로젝트 상태 업데이트 중 오류 발생: {str(e)}", exc_info=True)
        # 상태 업데이트 실패는 전체 작업을 중단시키지 않음 (로깅만)


def save_issue_to_database(
    engine,
    issue_number: str,
    title: str,
    issue_url: str,
    project_name: str,
    created_at: str,
    updated_at: str,
    is_good_first_issue: bool,
    is_bug: bool,
    is_documentation: bool,
    is_help_wanted: bool,
    is_enhancement: bool,
    is_feature: bool,
) -> bool:
    """
    이슈 정보를 데이터베이스에 저장합니다 (INSERT 전용).
    """
    if engine is None:
        logger.error("데이터베이스 엔진이 None입니다.")
        return False

    try:
        with engine.begin() as conn:
            insert_query = text(
                """
                INSERT INTO issue_analysis (
                    issue_number, issue_title, issue_url, project_name,
                    is_good_first_issue, is_bug, is_documentation, is_help_wanted, is_enhancement, is_feature,
                    is_invalid, created_at, updated_at
                )
                VALUES (
                    :issue_number, :issue_title, :issue_url, :project_name,
                    :is_good_first_issue, :is_bug, :is_documentation, :is_help_wanted, :is_enhancement, :is_feature,
                    :is_invalid, :created_at, :updated_at
                )
                """
            )
            conn.execute(
                insert_query,
                {
                    "issue_number": issue_number,
                    "issue_title": title,
                    "issue_url": issue_url,
                    "project_name": project_name,
                    "is_good_first_issue": is_good_first_issue,
                    "is_bug": is_bug,
                    "is_documentation": is_documentation,
                    "is_help_wanted": is_help_wanted,
                    "is_enhancement": is_enhancement,
                    "is_feature": is_feature,
                    "is_invalid": True,
                    "created_at": created_at,
                    "updated_at": updated_at,
                },
            )
            logger.debug(f"이슈 DB 저장 성공: {issue_number}")
            return True
    except Exception as e:
        # 하나라도 실패하면 전체 작업을 실패로 간주하기 위해 예외를 다시 올립니다.
        logger.error(
            f"이슈 DB 저장 실패: {issue_number}, 오류: {str(e)}", exc_info=True
        )
        raise


# ==================== GitHub API 함수 ====================
def parse_link_header(link_header: Optional[str]) -> Optional[str]:
    """
    Link 헤더에서 rel="next" URL을 추출합니다.
    
    예: <https://api.github.com/...?page=2>; rel="next", <...>; rel="last"
    """
    if not link_header:
        return None
    
    # rel="next"를 찾습니다
    match = re.search(r'<([^>]+)>;\s*rel="next"', link_header)
    if match:
        return match.group(1)
    return None


def fetch_all_issues(repo_owner: str, repo_name: str, token: str) -> list:
    """
    특정 GitHub 저장소의 모든 이슈를 가져옵니다.
    
    Args:
        repo_owner: 저장소 소유자 (예: "apache")
        repo_name: 저장소 이름 (예: "airflow")
        token: GitHub Personal Access Token
    
    Returns:
        모든 이슈의 리스트
    """
    url = f"https://api.github.com/repos/{repo_owner}/{repo_name}/issues"
    headers = {
        'Accept': 'application/vnd.github+json',
        'Authorization': f'Bearer {token}',
        'X-GitHub-Api-Version': '2022-11-28'
    }
    params = {
        "per_page": 100,  # 한 페이지당 최대 100개 (GitHub API 최대값)
        "page": 1,  # 첫 번째 페이지
    }
    
    all_issues = []
    current_url = url
    page = 1
    
    while current_url:
        logger.info(f"📄 페이지 {page} 요청 중...")
        
        response = requests.get(current_url, headers=headers, params=params)
        response.raise_for_status()  # HTTP 에러 체크
        
        items = response.json()
        # pull_request 키가 없거나 None인 경우만 이슈 (PR은 pull_request 키가 있고 값이 존재)
        issues_only = [item for item in items if not item.get("pull_request")]
        all_issues.extend(issues_only)

        # Link 헤더에서 다음 페이지 URL 추출
        link_header = response.headers.get("Link")
        next_url = parse_link_header(link_header)
        
        if next_url:
            current_url = next_url
            page += 1
            # params는 URL에 이미 포함되어 있으므로 초기화
            params = {}
        else:
            # 더 이상 다음 페이지가 없음
            current_url = None

    logger.info(f"\n✅ 총 {len(all_issues)}개의 이슈를 가져왔습니다!")
    return all_issues


def fetch_comments(comments_url: str, token: str) -> list:
    """
    이슈의 모든 댓글을 가져옵니다.
    
    Args:
        comments_url: 댓글 API URL
        token: GitHub Personal Access Token
        
    Returns:
        list: 댓글 body 리스트 (created_at 기준 오름차순 정렬)
    """
    url = comments_url
    headers = {
        'Accept': 'application/vnd.github+json',
        'Authorization': f'Bearer {token}',
        'X-GitHub-Api-Version': '2022-11-28'
    }

    response = requests.get(url, headers=headers)
    response.raise_for_status()

    # JSON 응답을 받아서 created_at 기준으로 오름차순 정렬
    comments = response.json()
    # created_at 기준으로 오름차순 정렬 (ISO 8601 형식 문자열이므로 문자열 비교로 정렬 가능)
    sorted_comments = sorted(comments, key=lambda x: x.get("created_at", ""))

    # 정렬된 댓글에서 body만 추출하여 리스트로 반환
    bodies = [
        comment.get("body", "")
        for comment in sorted_comments
        if comment.get("body") is not None
    ]
    return bodies


# ==================== 파일 저장 함수 ====================
def save_issue_to_file(issue_data: dict, project_name: str):
    """
    이슈 데이터를 MinIO에 저장합니다.
    GitHub API로 가져온 issue/댓글 데이터를 txt 형식으로 구성하여 저장합니다.
    """
    # MinIO 객체 경로: projects/{project_name}/issues/{issue_number}.txt
    object_name = f"projects/{project_name}/issues/{issue_data['issue_number']}.txt"

    # 파일 내용 생성
    content = "[이슈 제목]\n"
    content += issue_data["title"] + "\n\n"
    content += "[이슈 라벨]\n"

    # 라벨 처리
    labels = issue_data.get("labels", [])
    for label in labels:
        label_name = label.get("name", "")
        if label_name in [
            "good first issue",
            "bug",
            "documentation",
            "help wanted",
            "enhancement",
            "feature",
        ]:
            content += f"{label_name}\n"

    content += "\n"
    content += "[이슈 본문]\n"
    content += (issue_data.get("body") or "") + "\n\n"
    content += "[이슈 댓글]\n"

    # 댓글 추가
    comments = issue_data.get("comments", [])
    for comment in comments:
        content += comment + "\n\n"

    # MinIO에 업로드
    if upload_to_minio(object_name, content):
        logger.info(f"  파일 저장: {issue_data['issue_number']}.txt")
    else:
        logger.error(f"  파일 저장 실패: {issue_data['issue_number']}.txt")


# ==================== 유틸리티 및 메인 함수 ====================
def validate_github_url(url: str):
    """
    GitHub 저장소 URL 형식을 검증합니다.
    """
    # 양 끝 공백 제거 (프론트에서 trim 하더라도 방어적으로 한 번 더 처리)
    url = url.strip()

    # 기본 형식: https://github.com/{owner}/{repo}
    # 뒤에 /, 쿼리스트링, 추가 경로가 붙어 있어도 허용
    # ⚠️ raw string(r"...")에서는 '.' 앞에 역슬래시는 한 번만 써야 실제 정규식이 '\.'가 됩니다.
    #    여기서 '\\.'를 쓰면 정규식이 '\\.'가 되어 매칭이 깨집니다.
    github_pattern = r"^https://github\.com/[^/]+/[^/]+(?:[/?].*)?$"

    if not re.match(github_pattern, url):
        error_msg = (
            f"\n{'='*60}\n"
            f"❌ 잘못된 GitHub URL 형식입니다!\n"
            f"입력된 URL: {url}\n"
            f"올바른 형식: https://github.com/{{owner}}/{{repo}}\n"
            f"예시: https://github.com/apache/airflow\n"
            f"{'='*60}\n"
        )
        logger.error(error_msg)
        raise ValueError(error_msg.strip())


def extract_label_flags(issue_labels: list[dict]) -> dict:
    """
    GitHub 이슈의 label 리스트에서 주요 라벨 플래그를 추출합니다.
    """
    flags = {
        "is_good_first_issue": False,
        "is_bug": False,
        "is_documentation": False,
        "is_help_wanted": False,
        "is_enhancement": False,
        "is_feature": False,
    }

    for label in issue_labels:
        name = (label.get("name") or "").lower()
        if name == "good first issue":
            flags["is_good_first_issue"] = True
        elif name == "bug":
            flags["is_bug"] = True
        elif name == "documentation":
            flags["is_documentation"] = True
        elif name == "help wanted":
            flags["is_help_wanted"] = True
        elif name == "enhancement":
            flags["is_enhancement"] = True
        elif name == "feature":
            flags["is_feature"] = True

    return flags


def run(url: str, project_name: str):
    """
    GitHub API를 사용해 이슈/댓글을 가져와 MinIO와 DB에 저장합니다.
    """
    if not GITHUB_TOKEN:
        logger.error("GITHUB_TOKEN 환경 변수가 설정되지 않았습니다.")
        raise ValueError("GITHUB_TOKEN 환경 변수가 필요합니다.")

    # URL에서 owner와 repo 추출
    # 예: https://github.com/apache/airflow -> owner: apache, repo: airflow
    url_parts = url.rstrip("/").split("/")
    if len(url_parts) < 2:
        raise ValueError(f"잘못된 GitHub URL 형식: {url}")

    repo_owner = url_parts[-2]
    repo_name = url_parts[-1]

    logger.info(f"API 기반 수집 시작: {repo_owner}/{repo_name}")

    # DB 엔진은 한 번만 생성해서 재사용
    engine = get_pgsql_connection()
    if engine is None:
        raise ValueError("데이터베이스 연결 실패")

    # 모든 이슈 가져오기
    all_issues = fetch_all_issues(repo_owner, repo_name, GITHUB_TOKEN)
    logger.info(f"처리할 이슈 개수: {len(all_issues)}")

    for idx, issue in enumerate(all_issues, 1):
        issue_number = str(issue["number"])

        logger.info(f"[{idx}/{len(all_issues)}] 이슈 #{issue_number} 처리 중...")

        title = issue.get("title", "")
        issue_url = issue.get("html_url", "")
        issue_body = issue.get("body") or ""
        issue_comments_url = issue.get("comments_url", "")
        issue_created_at = issue.get("created_at", "")
        issue_updated_at = issue.get("updated_at", "")
        issue_labels = issue.get("labels", [])
        comments_count = issue.get("comments", 0)

        # 라벨 플래그 추출
        label_flags = extract_label_flags(issue_labels)

        # 댓글 가져오기
        comments = []
        if comments_count > 0 and issue_comments_url:
            try:
                comments = fetch_comments(issue_comments_url, GITHUB_TOKEN)
                logger.debug(f"  댓글 {len(comments)}개 가져옴")
            except Exception as e:
                logger.warning(f"  댓글 가져오기 실패: {str(e)}")

        # 이슈 데이터 딕셔너리 생성
        issue_data = {
            "issue_number": issue_number,
            "title": title,
            "body": issue_body,
            "comments": comments,
            "labels": issue_labels,
        }

        # MinIO에 파일 저장
        save_issue_to_file(issue_data, project_name)

        # DB에 이슈 정보 저장 (insert-only)
        save_issue_to_database(
            engine=engine,
            issue_number=issue_number,
            title=title,
            issue_url=issue_url,
            project_name=project_name,
            created_at=issue_created_at,
            updated_at=issue_updated_at,
            **label_flags,
        )

        logger.info(f"  ✓ 이슈 #{issue_number} 처리 완료")


def main(url: str) -> str:
    """
    Collector에서 사용하는 진입점 함수.
    GitHub API로 이슈를 가져와 MinIO와 DB에 저장하고 프로젝트 이름을 반환합니다.
    """
    logger.info(f"main 함수 시작: url={url}")

    validate_github_url(url)

    project_name = url.split("/")[-1].rstrip("/")
    logger.info(f"프로젝트 이름 추출: {project_name}")

    # 수집 시작: 상태를 RUNNING으로 업데이트
    update_project_status(project_name, "RUNNING")

    try:
        run(url=url, project_name=project_name)
        # 수집 성공: 상태를 DONE으로 업데이트
        update_project_status(project_name, "DONE")
        logger.info(f"수집 완료. 프로젝트 이름: {project_name}")
        return project_name
    except Exception as e:
        # 수집 실패: 상태를 FAILED로 업데이트
        update_project_status(project_name, "FAILED")
        logger.error(f"수집 실패. 프로젝트 이름: {project_name}, 오류: {str(e)}", exc_info=True)
        raise

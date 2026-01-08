import os
import json
import time
import logging
import sys
import io
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from minio import Minio
from minio.error import S3Error
import requests
import requests.exceptions
from typing import Optional

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    stream=sys.stdout,
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# ==================== 설정 상수 ====================
# Ollama API URL (.env 파일에서 로드)
OLLAMA_URL = os.getenv("OLLAMA_URL")
OLLAMA_API = f"{OLLAMA_URL}/api/generate" if OLLAMA_URL else None
MODEL_NAME = os.getenv("OLLAMA_MODEL_NAME", "gpt-oss:20b")
# collector/run_llama_model.py 기준으로 prompt는 collector/prompt에 있음
PROMPT_FILE = Path(__file__).parent / "prompt" / "prompt.txt"

# MinIO 설정 (.env 파일에서 로드)
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY")
MINIO_BUCKET_NAME = os.getenv("MINIO_BUCKET_NAME")

# 데이터베이스 연결 설정 (.env 파일에서 로드)
DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "database": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
}

# 분석 설정
ANALYSIS_CONFIG = {
    "max_retries": 3,
    "timeout": 300,
    "min_response_length": 100,
    "retry_delay": 2,
    "file_process_delay": 1,
    "max_tokens": 2000,
    "temperature": 0.7,
    "top_p": 0.9,
    "repeat_penalty": 1.1
}


# ==================== MinIO 함수 ====================
def get_minio_client() -> Minio:
    """
    MinIO 클라이언트를 생성하고 반환합니다.
    
    Returns:
        Minio: MinIO 클라이언트 객체
    """
    try:
        client = Minio(
            MINIO_ENDPOINT,
            access_key=MINIO_ACCESS_KEY,
            secret_key=MINIO_SECRET_KEY,
            secure=True
        )
        # 버킷 존재 확인, 없으면 생성
        if not client.bucket_exists(MINIO_BUCKET_NAME):
            client.make_bucket(MINIO_BUCKET_NAME)
            logger.info(f"MinIO 버킷 생성: {MINIO_BUCKET_NAME}")
        return client
    except Exception as e:
        logger.error(f"MinIO 클라이언트 생성 실패: {str(e)}")
        return None


def upload_to_minio(object_name: str, content: str, content_type: str = 'text/plain; charset=utf-8') -> bool:
    """
    MinIO에 파일을 업로드합니다.
    
    Args:
        object_name: MinIO 객체 이름 (경로 포함)
        content: 업로드할 파일 내용
        content_type: 파일 타입
        
    Returns:
        bool: 업로드 성공 여부
    """
    client = get_minio_client()
    if client is None:
        return False
    
    try:
        content_bytes = content.encode('utf-8')
        content_stream = io.BytesIO(content_bytes)
        client.put_object(
            MINIO_BUCKET_NAME,
            object_name,
            content_stream,
            length=len(content_bytes),
            content_type=content_type
        )
        logger.debug(f"MinIO 업로드 성공: {object_name}")
        return True
    except S3Error as e:
        logger.error(f"MinIO 업로드 실패: {object_name}, 오류: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"MinIO 업로드 실패: {object_name}, 오류: {str(e)}")
        return False


def download_from_minio(object_name: str) -> str | None:
    """
    MinIO에서 파일을 다운로드합니다.
    
    Args:
        object_name: MinIO 객체 이름 (경로 포함)
        
    Returns:
        str: 파일 내용, 실패 시 None
    """
    client = get_minio_client()
    if client is None:
        return None
    
    try:
        response = client.get_object(MINIO_BUCKET_NAME, object_name)
        content = response.read().decode('utf-8')
        response.close()
        response.release_conn()
        return content
    except S3Error as e:
        if e.code == 'NoSuchKey':
            logger.debug(f"MinIO 객체 없음: {object_name}")
        else:
            logger.error(f"MinIO 다운로드 실패: {object_name}, 오류: {str(e)}")
        return None
    except Exception as e:
        logger.error(f"MinIO 다운로드 실패: {object_name}, 오류: {str(e)}")
        return None


def list_minio_objects(prefix: str) -> list[str]:
    """
    MinIO에서 특정 prefix로 시작하는 객체 목록을 가져옵니다.
    
    Args:
        prefix: 객체 이름 prefix (경로)
        
    Returns:
        list[str]: 객체 이름 목록
    """
    client = get_minio_client()
    if client is None:
        return []
    
    try:
        objects = client.list_objects(MINIO_BUCKET_NAME, prefix=prefix, recursive=True)
        object_names = [obj.object_name for obj in objects]
        return object_names
    except Exception as e:
        logger.error(f"MinIO 객체 목록 조회 실패: {prefix}, 오류: {str(e)}")
        return []


def object_exists_in_minio(object_name: str) -> bool:
    """
    MinIO에 객체가 존재하는지 확인합니다.
    
    Args:
        object_name: MinIO 객체 이름 (경로 포함)
        
    Returns:
        bool: 객체 존재 여부
    """
    client = get_minio_client()
    if client is None:
        return False
    
    try:
        client.stat_object(MINIO_BUCKET_NAME, object_name)
        return True
    except S3Error as e:
        if e.code == 'NoSuchKey':
            return False
        logger.error(f"MinIO 객체 확인 실패: {object_name}, 오류: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"MinIO 객체 확인 실패: {object_name}, 오류: {str(e)}")
        return False


# ==================== 유틸리티 함수 ====================
def load_prompt_template(prompt_file: Path) -> str:
    """프롬프트 템플릿 파일을 로드합니다."""
    with open(prompt_file, 'r', encoding='utf-8') as f:
        return f.read()


def get_txt_files(project_name: str) -> list[str]:
    """
    MinIO에서 프로젝트의 .txt 파일 목록을 반환합니다.
    
    Args:
        project_name: 프로젝트 이름
        
    Returns:
        list[str]: 파일명 목록
    """
    prefix = f"projects/{project_name}/issues/"
    objects = list_minio_objects(prefix)
    
    txt_files = []
    for object_name in objects:
        filename = object_name.split('/')[-1]
        if filename.endswith('.txt'):
            txt_files.append(filename)
    
    return sorted(txt_files)


def get_analyzed_issue_numbers(project_name: str, model_name: str) -> set:
    """
    이미 분석된 이슈 번호 목록을 가져옵니다.
    
    Args:
        project_name: 프로젝트 이름
        model_name: 모델 이름
        
    Returns:
        set: 이미 분석된 이슈 번호 집합
    """
    # MinIO prefix: projects/{project_name}/{model_name}-results/
    prefix = f"projects/{project_name}/{model_name}-results/"
    objects = list_minio_objects(prefix)
    
    analyzed_issues = set()
    for object_name in objects:
        # 파일명에서 이슈 번호 추출 (예: "projects/airflow/gpt-oss:20b-results/12345.json" -> "12345")
        filename = object_name.split('/')[-1]
        if filename.endswith('.json'):
            issue_number = filename[:-5]  # .json 제거
            try:
                # 숫자로 변환 가능한지 확인
                int(issue_number)
                analyzed_issues.add(issue_number)
            except ValueError:
                # 숫자가 아니면 무시
                continue
    
    logger.info(f"이미 분석된 이슈 개수: {len(analyzed_issues)}")
    return analyzed_issues


# ==================== 데이터베이스 함수 ====================
def get_pgsql_connection(
    host: str = None,
    port: int = None,
    dbname: str = None,
    user: str = None,
    password: str = None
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


def update_analysis_to_database(engine, data: list[dict], project_name: str, model_name: str, batch_size: int = 10):
    """
    분석 결과를 데이터베이스에 업데이트합니다.
    """
    logger.info("=" * 50)
    logger.info(f"데이터베이스 업데이트 시작: {len(data)}개 레코드")
    
    update_query = text("""
        UPDATE issue_analysis SET
            contribution_suitability = :contribution_suitability,
            technical_difficulty = :technical_difficulty,
            issue_summary = :issue_summary,
            issue_cause = :issue_cause,
            model_name = :model_name,
            is_invalid = FALSE
        WHERE project_name = :project_name
        AND issue_number = :issue_number
        AND model_name = :model_name
        AND deleted_at IS NULL
    """)
    
    success_count = 0
    failed_count = 0
    updated_count = 0
    
    for idx, item in enumerate(data, 1):
        try:
            with engine.begin() as conn:
                update_result = conn.execute(update_query, item)
                if update_result.rowcount > 0:
                    updated_count += 1
                else:
                    failed_count += 1
                    logger.warning(f"  이슈 {item.get('issue_number', 'unknown')} 업데이트 실패 (레코드 없음)")
            
            if idx % batch_size == 0 or idx == len(data):
                logger.info(f"  데이터베이스 업데이트 진행: {idx}/{len(data)} (업데이트: {updated_count}, 실패: {failed_count})")
        except Exception as e:
            failed_count += 1
            logger.error(f"  이슈 {item.get('issue_number', 'unknown')} 트랜잭션 실패: {str(e)}")
            continue
    
    logger.info("=" * 50)
    logger.info(f"데이터베이스 업데이트 완료! (업데이트: {updated_count}, 실패: {failed_count})")


# ==================== 분석 함수 ====================
def analyze_issue(
    issue_text: str,
    prompt_template: str,
    model_name: str,
    session: requests.Session,
    config: dict = None
) -> str:
    """
    이슈 텍스트를 분석합니다.
    
    Args:
        issue_text: 분석할 이슈 텍스트
        prompt_template: 프롬프트 템플릿
        model_name: 사용할 모델 이름
        session: requests 세션 객체
        config: 분석 설정 딕셔너리
    
    Returns:
        분석 결과 텍스트
    """
    if config is None:
        config = ANALYSIS_CONFIG
    
    prompt = f"{prompt_template}\n{issue_text}"
    start_time = time.time()
    max_retries = config["max_retries"]
    
    for attempt in range(max_retries):
        try:
            response = session.post(
                OLLAMA_API,
                json={
                    "model": model_name,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "num_predict": config["max_tokens"],
                        "temperature": config["temperature"],
                        "top_p": config["top_p"],
                        "repeat_penalty": config["repeat_penalty"]
                    }
                },
                timeout=config["timeout"]
            )
            
            data = response.json()
            elapsed = time.time() - start_time
            logger.info(f"분석 완료 (소요시간: {elapsed:.1f}초, 시도: {attempt + 1})")
            
            response_text = data.get("response", "")
            
            # 응답이 너무 짧거나 불완전한 경우 재시도
            if len(response_text) < config["min_response_length"]:
                logger.warning(f"응답이 너무 짧음 ({len(response_text)}자), 재시도...")
                if attempt < max_retries - 1:
                    time.sleep(config["retry_delay"])
                    continue
            
            return response_text
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON 파싱 오류 (시도 {attempt + 1}): {e}")
            logger.error(f"응답 내용: {response.text[:200]}...")
            if attempt < max_retries - 1:
                time.sleep(config["retry_delay"])
                continue
            return "응답 파싱 오류"
            
        except requests.exceptions.RequestException as e:
            logger.error(f"요청 오류 (시도 {attempt + 1}): {e}")
            if attempt < max_retries - 1:
                time.sleep(config["retry_delay"])
                continue
            return "요청 오류"
    
    return "최대 재시도 횟수 초과"


# ==================== 파일 처리 함수 ====================
def parse_issue_file(project_name: str, filename: str) -> tuple[str, str, str, str]:
    """
    MinIO에서 이슈 파일을 다운로드하고 제목, URL, 이슈 번호, 이슈 등록 시간, 이슈 텍스트를 추출합니다.
    
    Args:
        project_name: 프로젝트 이름
        filename: 파일명
        
    Returns:
        (title, url, issue_number, issue_created_at, issue_text) 튜플
    """
    # MinIO 객체 경로: projects/{project_name}/issues/{filename}
    object_name = f"projects/{project_name}/issues/{filename}"
    issue_text = download_from_minio(object_name)
    
    if issue_text is None:
        raise FileNotFoundError(f"MinIO에서 파일을 찾을 수 없습니다: {object_name}")
    
    lines = issue_text.split('\n')
    title_line = lines[0] if len(lines) > 0 else ""
    url_line = lines[1] if len(lines) > 1 else ""
    issue_created_at_line = lines[2] if len(lines) > 2 else ""
    
    title = title_line.split("·")[0].replace("제목: ", "").strip()
    url = url_line.replace("URL: ", "").strip()
    issue_created_at = issue_created_at_line.replace("시간: ", "").strip()  
    issue_number = url.split("/")[-1]
    
    return title, url, issue_number, issue_created_at, issue_text


def parse_analysis_result(analysis_text: str, filename: str) -> dict:
    """
    분석 결과 텍스트를 JSON으로 파싱합니다.
    
    Args:
        analysis_text: 분석 결과 텍스트
        filename: 원본 파일명
    
    Returns:
        파싱된 분석 결과 딕셔너리, 실패 시 None
    """
    try:
        return json.loads(analysis_text)
    except json.JSONDecodeError:
        logger.warning(f"  ⚠️  JSON 파싱 실패: {filename}")
        return None


def save_analysis_result(analysis: dict, issue_number: str, project_name: str, model_name: str):
    """
    분석 결과를 MinIO에 JSON 파일로 저장합니다.
    
    Args:
        analysis: 분석 결과 딕셔너리
        issue_number: 이슈 번호
        project_name: 프로젝트 이름
        model_name: 모델 이름
    """
    # MinIO 객체 경로: projects/{project_name}/{model_name}-results/{issue_number}.json
    object_name = f"projects/{project_name}/{model_name}-results/{issue_number}.json"
    content = json.dumps(analysis, ensure_ascii=False, indent=2)
    
    if upload_to_minio(object_name, content, content_type='application/json; charset=utf-8'):
        logger.debug(f"분석 결과 저장 완료: {issue_number}.json")
    else:
        logger.error(f"분석 결과 저장 실패: {issue_number}.json")


def extract_analysis_fields(analysis: dict) -> dict:
    """
    분석 결과에서 필요한 필드를 추출합니다.
    
    Args:
        analysis: 분석 결과 딕셔너리
    
    Returns:
        추출된 필드 딕셔너리
    """
    return {
        "contribution_suitability": analysis.get("기여 적합성", ""),
        "technical_difficulty": analysis.get("기술적인 난이도", ""),
        "issue_summary": analysis.get("이슈 내용 요약", ""),
        "issue_cause": analysis.get("원인", ""),
    }


def process_issue_file(
    filename: str,
    prompt_template: str,
    model_name: str,
    session: requests.Session,
    project_name: str,
    analyzed_issues: set = None,
    config: dict = None
) -> dict | None:
    """
    단일 이슈 파일을 처리합니다.
    
    Args:
        filename: 파일명
        prompt_template: 프롬프트 템플릿
        model_name: 모델 이름
        session: requests 세션
        project_name: 프로젝트 이름
        analyzed_issues: 이미 분석된 이슈 번호 집합 (선택사항)
        config: 분석 설정
    
    Returns:
        처리된 데이터 딕셔너리, 실패 시 None
    """
    if analyzed_issues is None:
        analyzed_issues = set()
    
    # 파일 파싱 (이슈 번호 확인을 위해 먼저 파싱)
    title, url, issue_number, issue_created_at, issue_text = parse_issue_file(project_name, filename)
    
    # 이미 분석된 이슈인지 확인
    if issue_number in analyzed_issues:
        logger.info(f"  이미 분석됨: {filename} (이슈 번호: {issue_number})")
        # MinIO에서 기존 분석 결과 로드
        json_object_name = f"projects/{project_name}/{model_name}-results/{issue_number}.json"
        if object_exists_in_minio(json_object_name):
            try:
                json_content = download_from_minio(json_object_name)
                if json_content:
                    analysis = json.loads(json_content)
                    fields = extract_analysis_fields(analysis)
                    return {
                        "issue_number": issue_number,
                        "contribution_suitability": fields["contribution_suitability"],
                        "technical_difficulty": fields["technical_difficulty"],
                        "issue_summary": fields["issue_summary"],
                        "issue_cause": fields["issue_cause"],
                        "project_name": project_name,
                        "model_name": model_name,
                    }
            except Exception as e:
                logger.warning(f"  기존 분석 결과 로드 실패: {str(e)}, 재분석 진행")
        else:
            logger.warning(f"  분석 결과 파일이 없음: {json_object_name}, 재분석 진행")
    
    # 이슈 분석
    analysis_text = analyze_issue(issue_text, prompt_template, model_name, session, config)
    
    # 분석 결과 파싱
    analysis = parse_analysis_result(analysis_text, filename)
    if analysis is None:
        return None
    
    # 결과 저장
    save_analysis_result(analysis, issue_number, project_name, model_name)
    
    # 필드 추출
    fields = extract_analysis_fields(analysis)
    
    # 데이터 구성
    return {
        "issue_number": issue_number,
        "contribution_suitability": fields["contribution_suitability"],
        "technical_difficulty": fields["technical_difficulty"],
        "issue_summary": fields["issue_summary"],
        "issue_cause": fields["issue_cause"],
        "project_name": project_name,
        "model_name": model_name,
    }


# ==================== 메인 함수 ====================
def main(project_name: str):
    """
    메인 실행 함수
    
    Args:
        project_name: 프로젝트 이름
    """
    logger.info("=" * 60)
    logger.info(f"프로젝트 분석 시작: {project_name}")
    logger.info("=" * 60)
    
    # 초기화
    logger.info("\n[1/4] 초기화 중...")
    prompt_template = load_prompt_template(PROMPT_FILE)
    session = requests.Session()
    engine = get_pgsql_connection()
    
    if engine is None:
        logger.error("❌ 데이터베이스 연결 실패. 프로그램을 종료합니다.")
        return
    
    logger.info("✓ 데이터베이스 연결 성공")
    logger.info("✓ 프롬프트 템플릿 로드 완료")
    
    # MinIO 연결 확인
    minio_client = get_minio_client()
    if minio_client is None:
        logger.error("❌ MinIO 연결 실패. 프로그램을 종료합니다.")
        return
    logger.info("✓ MinIO 연결 성공")
    
    # 이미 분석된 이슈 확인
    analyzed_issues = get_analyzed_issue_numbers(project_name, MODEL_NAME)
    if analyzed_issues:
        logger.info(f"✓ 이미 분석된 이슈 {len(analyzed_issues)}개 발견. 재개 모드로 진행합니다.")
    
    # 파일 목록 수집 및 개수 파악
    logger.info("\n[2/4] 분석 대상 파일 확인 중...")
    txt_files = get_txt_files(project_name)
    total_files = len(txt_files)
    
    if total_files == 0:
        logger.warning("⚠️  처리할 파일이 없습니다.")
        return
    
    logger.info(f"✓ 총 {total_files}개의 파일이 발견되었습니다.")
    logger.info(f"  - MinIO 경로: projects/{project_name}/issues/")
    logger.info(f"  - 결과 저장 경로: projects/{project_name}/{MODEL_NAME}-results/")
    
    # 파일 처리 시작
    logger.info(f"\n[3/4] 파일 분석 시작 (총 {total_files}개 파일)")
    logger.info("=" * 60)
    start_time = time.time()
    data = []
    
    for idx, filename in enumerate(txt_files, 1):
        progress_percent = (idx / total_files) * 100
        elapsed_time = time.time() - start_time
        avg_time_per_file = elapsed_time / idx if idx > 0 else 0
        estimated_remaining = avg_time_per_file * (total_files - idx)
        
        logger.info(f"\n[{idx}/{total_files}] ({progress_percent:.1f}%) 처리 중: {filename}")
        logger.info(f"  진행 시간: {elapsed_time:.1f}초 | 예상 남은 시간: {estimated_remaining:.1f}초")
        
        file_start_time = time.time()
        result = process_issue_file(
            filename=filename,
            prompt_template=prompt_template,
            model_name=MODEL_NAME,
            session=session,
            project_name=project_name,
            analyzed_issues=analyzed_issues,
            config=ANALYSIS_CONFIG
        )
        file_elapsed = time.time() - file_start_time
        
        # 결과가 있으면 analyzed_issues에 추가 (다음 반복에서 중복 체크)
        if result and result.get("issue_number"):
            analyzed_issues.add(result["issue_number"])
        
        if result:
            data.append(result)
        
        # 누적 통계 계산
        success_count = len(data)
        failed_count = idx - success_count
        success_rate = (success_count / idx) * 100 if idx > 0 else 0
        
        if result:
            logger.info(f"  ✓ 완료 (소요시간: {file_elapsed:.1f}초)")
        else:
            logger.warning(f"  ✗ 실패 (소요시간: {file_elapsed:.1f}초)")
        
        logger.info(f"  누적: 성공 {success_count}개 / 실패 {failed_count}개 (성공률: {success_rate:.1f}%)")
        
        # 각 파일 처리 후 잠시 대기
        time.sleep(ANALYSIS_CONFIG["file_process_delay"])
    
    total_elapsed = time.time() - start_time
    logger.info("\n" + "=" * 60)
    logger.info(f"[3/4] 파일 분석 완료")
    logger.info(f"  총 소요 시간: {total_elapsed:.1f}초 ({total_elapsed/60:.1f}분)")
    logger.info(f"  처리 결과: 성공 {len(data)}개 / 실패 {total_files - len(data)}개 / 전체 {total_files}개")
    if total_files > 0:
        final_success_rate = (len(data) / total_files) * 100
        logger.info(f"  최종 성공률: {final_success_rate:.1f}%")
    
    # 데이터베이스 업데이트
    logger.info(f"\n[4/4] 데이터베이스 저장 중...")
    if data:
        update_analysis_to_database(engine, data, project_name, MODEL_NAME)
        logger.info("=" * 60)
        logger.info("✓ 모든 작업 완료!")
        logger.info(f"  - 프로젝트: {project_name}")
        logger.info(f"  - 분석 완료 파일: {len(data)}개")
        logger.info(f"  - 결과 저장 경로: projects/{project_name}/{MODEL_NAME}-results/")
        logger.info("=" * 60)
    else:
        logger.warning("⚠️  업데이트할 데이터가 없습니다.")
        logger.info("=" * 60)
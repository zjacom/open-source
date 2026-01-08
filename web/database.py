"""
데이터베이스 연결 및 유틸리티 함수
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
import logging

logger = logging.getLogger(__name__)

# 데이터베이스 연결 설정 (.env 파일에서 로드)
DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "database": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
}

# 전역 엔진 인스턴스
_engine = None


def get_db_engine():
    """데이터베이스 엔진을 반환합니다 (싱글톤 패턴)"""
    global _engine
    if _engine is None:
        try:
            engine = create_engine(
                f"postgresql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
            )
            # 연결 테스트
            with engine.connect() as conn:
                logger.info("PostgreSQL 연결 성공")
            _engine = engine
        except SQLAlchemyError as e:
            logger.error(f"데이터베이스 연결 오류: {e}")
            raise
    return _engine


"""환경 설정. 값은 환경변수 또는 저장소 루트의 .env 에서 읽는다 (접두사 LT_)."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[4]  # 저장소 루트


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="LT_", env_file=ROOT / ".env", extra="ignore"
    )

    env: str = "dev"
    # Docker(PostgreSQL)에서는 postgresql+psycopg://... , 로컬 개발은 SQLite 파일
    database_url: str = f"sqlite:///{(ROOT / 'var' / 'laughtale.db').as_posix()}"

    # 인증
    secret_key: str = Field(default="dev-only-change-me-0123456789abcdef", min_length=32)
    access_token_minutes: int = 60 * 12
    cookie_secure: bool = False  # HTTPS 로 서비스할 때 true
    backup_dir: Path = ROOT / "var" / "backups"
    backup_keep: int = 14  # 최근 N개만 보관
    allow_signup: bool = True  # 공개 가입 (끄려면 LT_ALLOW_SIGNUP=false)

    # 외부 API 키 (무료 발급, 없으면 해당 기능만 비활성)
    fred_api_key: str | None = None
    dart_api_key: str | None = None  # 국내 재무 (opendart.fss.or.kr 무료 발급). 없으면 Yahoo 재무로 대체
    # SEC EDGAR 는 요청자 표시(User-Agent)를 요구. 공개 서버로 쓸 때는 연락 가능한 값으로 .env 에 지정
    sec_user_agent: str = "laughtale-research/0.1 (personal research tool)"
    fundamentals_ttl_days: int = 7  # 재무 캐시 갱신 주기
    krx_id: str | None = None
    krx_pw: str | None = None
    toss_client_id: str | None = None
    toss_client_secret: str | None = None
    kis_app_key: str | None = None
    kis_app_secret: str | None = None
    kis_account: str | None = None
    kis_paper: bool = True  # 한국투자 모의투자 기본

    cors_origins: list[str] = ["http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()

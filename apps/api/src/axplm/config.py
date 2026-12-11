from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AXPLM_", env_file=".env", extra="ignore")

    environment: str = "development"
    database_url: str = "sqlite:///./axplm.db"
    auth_mode: str = "development"
    keycloak_issuer: str = "http://localhost:8081/realms/ax-enterprise"
    keycloak_audience: str = "axplm-api"
    ai_enabled: bool = False
    ai_base_url: str = "http://localhost:8001/v1"
    ai_model: str = "qualified-onprem-model"
    nats_url: str = "nats://localhost:4222"
    search_enabled: bool = False
    opensearch_url: str = "http://localhost:9200"
    opensearch_index: str = "axplm-records-v1"
    opensearch_timeout_seconds: float = 2.0
    opensearch_username: str = ""
    opensearch_password: str = ""
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "axplm"
    minio_secret_key: str = "change-me-now"
    minio_bucket: str = "axplm-files"
    minio_secure: bool = False
    upload_session_minutes: int = 15
    # 쉼표 구분 허용 확장자. 형식별 content-type 대응은 file_policy.CONTENT_TYPES에 둔다.
    allowed_file_extensions: str = (
        "pdf,docx,xlsx,pptx,dwg,dxf,step,stp,igs,iges,png,jpg,jpeg,zip,txt,csv"
    )
    checkout_hours: int = 24
    clamav_host: str = "localhost"
    clamav_port: int = 3310
    file_scanner_poll_seconds: float = 2.0
    auto_create_schema: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()

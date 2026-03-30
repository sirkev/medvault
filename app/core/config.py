from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "CareWise AI"
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5450/carewise_db"
    GOOGLE_API_KEY: str = ""

    # Embedding configuration
    EMBEDDING_MODEL: str = "models/gemini-embedding-001"
    EMBEDDING_DIMENSION: int = 3072  # Dimension for gemini-embedding-001

    # Pipeline configuration
    MAX_CHUNK_TOKENS: int = 800
    CHUNK_OVERLAP_PERCENT: float = 0.12  # 12% overlap between chunks
    MAX_UPLOAD_SIZE_MB: int = 50
    SUPPORTED_FILE_TYPES: list = [
        "text/plain",
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ]

    # Validation
    VALIDATION_RECALL_THRESHOLD: float = 0.7  # Minimum recall@K for pass

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

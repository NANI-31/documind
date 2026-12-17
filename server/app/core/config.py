from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "documind-api"
    environment: str = "development"
    port: int = 8000
    cors_origin: str = "http://localhost:5173"

    mongodb_uri: str = ""
    mongo_uri: str = ""
    mongodb_db_name: str = "documind"

    jwt_access_secret: str = ""
    jwt_refresh_secret: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    r2_endpoint: str = ""
    r2_bucket: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""

    hf_token: str = ""
    hf_embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_provider: str = "auto"
    embedding_model: str = "openai/text-embedding-3-small"
    embedding_dimensions: int = 384
    atlas_vector_index_name: str = "vector_index"

    llm_api_key: str = ""
    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_model: str = "openai/gpt-4o-mini"

    @property
    def db_uri(self) -> str:
        """Return whichever MongoDB connection string is configured."""
        return self.mongodb_uri or self.mongo_uri

    @property
    def cors_origins_list(self) -> list[str]:
        """Split the comma-separated CORS origins string into a clean list."""
        return [origin.strip() for origin in self.cors_origin.split(",") if origin.strip()]


settings = Settings()

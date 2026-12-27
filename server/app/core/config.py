import os
from pathlib import Path
from types import SimpleNamespace
from dotenv import load_dotenv

SERVER_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(SERVER_ROOT / ".env")

APP_NAME = os.getenv("APP_NAME", "documind-api")
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
PORT = int(os.getenv("PORT", "8000") or "8000")
CORS_ORIGIN = os.getenv("CORS_ORIGIN", "http://localhost:5173")

MONGODB_URI = os.getenv("MONGODB_URI", "")
MONGO_URI = os.getenv("MONGO_URI", "")
MONGODB_DB_NAME = os.getenv("MONGODB_DB_NAME", "documind")

JWT_ACCESS_SECRET = os.getenv("JWT_ACCESS_SECRET", "")
JWT_REFRESH_SECRET = os.getenv("JWT_REFRESH_SECRET", "")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15") or "15")
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7") or "7")

R2_ENDPOINT = os.getenv("R2_ENDPOINT", "")
R2_BUCKET = os.getenv("R2_BUCKET", "")
R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID", "")
R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY", "")

HF_TOKEN = os.getenv("HF_TOKEN", "")
HF_EMBEDDING_MODEL = os.getenv("HF_EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "auto")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "openai/text-embedding-3-small")
EMBEDDING_DIMENSIONS = int(os.getenv("EMBEDDING_DIMENSIONS", "384") or "384")
ATLAS_VECTOR_INDEX_NAME = os.getenv("ATLAS_VECTOR_INDEX_NAME", "vector_index")

LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-4o-mini")

DB_URI = MONGODB_URI or MONGO_URI
CORS_ORIGINS_LIST = [origin.strip() for origin in CORS_ORIGIN.split(",") if origin.strip()]

settings = SimpleNamespace(
    app_name=APP_NAME,
    environment=ENVIRONMENT,
    port=PORT,
    cors_origin=CORS_ORIGIN,
    mongodb_uri=MONGODB_URI,
    mongo_uri=MONGO_URI,
    mongodb_db_name=MONGODB_DB_NAME,
    jwt_access_secret=JWT_ACCESS_SECRET,
    jwt_refresh_secret=JWT_REFRESH_SECRET,
    jwt_algorithm=JWT_ALGORITHM,
    access_token_expire_minutes=ACCESS_TOKEN_EXPIRE_MINUTES,
    refresh_token_expire_days=REFRESH_TOKEN_EXPIRE_DAYS,
    r2_endpoint=R2_ENDPOINT,
    r2_bucket=R2_BUCKET,
    r2_access_key_id=R2_ACCESS_KEY_ID,
    r2_secret_access_key=R2_SECRET_ACCESS_KEY,
    hf_token=HF_TOKEN,
    hf_embedding_model=HF_EMBEDDING_MODEL,
    embedding_provider=EMBEDDING_PROVIDER,
    embedding_model=EMBEDDING_MODEL,
    embedding_dimensions=EMBEDDING_DIMENSIONS,
    atlas_vector_index_name=ATLAS_VECTOR_INDEX_NAME,
    llm_api_key=LLM_API_KEY,
    llm_base_url=LLM_BASE_URL,
    llm_model=LLM_MODEL,
    db_uri=DB_URI,
    cors_origins_list=CORS_ORIGINS_LIST,
)

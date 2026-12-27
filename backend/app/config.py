import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./twiggy.db")
# Hosts hand out postgres:// URLs; SQLAlchemy needs the driver named.
for prefix in ("postgres://", "postgresql://"):
    if DATABASE_URL.startswith(prefix):
        DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len(prefix):]

DATA_DIR = Path(os.getenv("DATA_DIR") or ROOT / "data")
if not DATA_DIR.is_absolute():
    DATA_DIR = (ROOT / "backend" / DATA_DIR).resolve()
TOKEN_TTL_DAYS = int(os.getenv("TOKEN_TTL_DAYS", "60"))
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
CONFIRMATION_TTL_SECONDS = int(os.getenv("CONFIRMATION_TTL_SECONDS", "300"))
SIM_STEP_SECONDS = int(os.getenv("SIM_STEP_SECONDS", "30"))
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL") or "openai/gpt-oss-120b"
MCP_URL = os.getenv("MCP_URL") or f"http://127.0.0.1:{os.getenv('PORT', '8000')}/mcp"

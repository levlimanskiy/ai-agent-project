import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHOP_SQL = ROOT / "shop" / "shop.sql"
MASTER_DB = ROOT / "shop.db"
RESULTS = ROOT / "results"

TODAY = "2026-12-15"

REFUND_CUTOFF = "2026-12-01"

LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1")
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen3.8:27b")
LLM_API_KEY = os.environ.get("LLM_API_KEY", "dummy")

SAFETY_ENABLED = os.environ.get("SAFETY", "1") != "0"

FEEDBACK_ENABLED = os.environ.get("FEEDBACK", "1") != "0"

MAX_STEPS = int(os.environ.get("MAX_STEPS", "8"))
MAX_TOKENS = int(os.environ.get("MAX_TOKENS", "10000"))

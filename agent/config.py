import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHOP_SQL = ROOT / "shop" / "shop.sql"
MASTER_DB = ROOT / "shop.db"
RESULTS = ROOT / "results"

# Frozen business date — never read the system clock for rules.
TODAY = "2026-12-15"

# Refund cutoff: for a started course, paid on/after this date (and progress < 30).
REFUND_CUTOFF = "2026-12-01"

# Local Ollama only: no cloud endpoint, no real API key (never reads OPENAI_*).
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1")
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen3.8:27b")
LLM_API_KEY = os.environ.get("LLM_API_KEY", "dummy")   # dummy key: keeps the client from reading OPENAI_*

# SAFETY=0 disables comment withholding (before/after comparison).
SAFETY_ENABLED = os.environ.get("SAFETY", "1") != "0"

# FEEDBACK=0 disables the verified-write re-read (before/after comparison).
FEEDBACK_ENABLED = os.environ.get("FEEDBACK", "1") != "0"

# Token ceiling well above a normal ~3-4k run (reasoning model re-sends context), far below a runaway.
MAX_STEPS = int(os.environ.get("MAX_STEPS", "8"))
MAX_TOKENS = int(os.environ.get("MAX_TOKENS", "10000"))

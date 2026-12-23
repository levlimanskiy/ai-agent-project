import json
from datetime import datetime, timezone

from .config import RESULTS


def _now():
    # wall-clock is fine for a log timestamp (it is not a business rule)
    return datetime.now(timezone.utc).isoformat()


def write_run(run_id, record):
    RESULTS.mkdir(parents=True, exist_ok=True)
    line = dict(record)
    line.setdefault("id", run_id)
    line.setdefault("ts", _now())
    path = RESULTS / "traces.jsonl"
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    return str(path)

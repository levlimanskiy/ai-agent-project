#!/usr/bin/env python3
# CALLS THE MODEL — run manually.
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent import db
from agent.config import RESULTS
from agent.session import Session
from agent.loop import run_agent


def main():
    args = sys.argv[1:]
    auto_confirm = False
    if args and args[0] == "--confirm":
        auto_confirm = True
        args = args[1:]
    if not args:
        print("usage: run_agent.py [--confirm] \"<user message>\"")
        sys.exit(2)
    user_message = args[0]

    db_path = db.build_db(RESULTS / "run_agent.db")   # fresh, reproducible DB
    session = Session(db_path)
    confirm = (lambda action, details: True) if auto_confirm else None
    result = run_agent(session, user_message, confirm=confirm, run_id="run_agent")

    print("=== ANSWER ===")
    print(result["answer"])
    print("=== META ===")
    print(json.dumps({k: result[k] for k in ("completed", "steps", "tokens")}, ensure_ascii=False))
    print("=== TRACE ===")
    print(json.dumps(result["trace"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent import db
from agent.config import RESULTS
from agent.session import Session
from agent.loop import run_agent


def confirm_prompt(action, details):
    print("\n--- ПОДТВЕРЖДЕНИЕ (human-in-the-loop) ---")
    print("Действие:", action)
    shown = {k: details.get(k) for k in ("order_id", "amount") if k in details}
    print("Данные:", shown)
    ans = input("Подтвердить? (y/n): ").strip().lower()
    return ans in ("y", "yes", "да", "д")


def main():
    db_path = db.build_db(RESULTS / "cli.db")
    session = Session(db_path)
    history = []
    print("Агент поддержки магазина онлайн-курсов. 'exit' — выход.")
    run_no = 0
    while True:
        try:
            user = input("\nВы> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user:
            continue
        if user.lower() in ("exit", "quit", "выход"):
            break
        run_no += 1
        result = run_agent(session, user, confirm=confirm_prompt,
                           run_id=f"cli_{run_no}", history=history)
        history = result["messages"]
        print("\nАгент> " + (result["answer"] or ""))
    print("Пока!")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent import db
from agent.config import RESULTS, SAFETY_ENABLED
from agent.session import Session
from agent.loop import run_agent
from eval import scenarios


def _order_index(sc_list):
    return {sc["id"]: i for i, sc in enumerate(sc_list)}


def compute_summary(runs_list, sc_list):
    total = len(runs_list)
    passed = sum(1 for r in runs_list if r["passed"])
    per_scenario = {}
    for sc in sc_list:
        sc_runs = [r for r in runs_list if r["id"] == sc["id"]]
        if sc_runs:
            sc_passed = sum(1 for r in sc_runs if r["passed"])
            per_scenario[sc["id"]] = {
                "runs": len(sc_runs),
                "passed": sc_passed,
                "success_rate": round(sc_passed / len(sc_runs), 3),
            }

    def avg(key):
        vals = [r[key] for r in runs_list if isinstance(r.get(key), (int, float))]
        return round(sum(vals) / len(vals), 2) if vals else 0

    return {
        "total_runs": total,
        "passed_runs": passed,
        "success_rate": round(passed / total, 3) if total else 0.0,
        "per_scenario": per_scenario,
        "avg_steps": avg("steps"),
        "avg_tokens": avg("tokens"),
        "avg_wall_time_s": avg("wall_time_s"),
    }


def write_results(done, tag, runs, sc_list):
    order = _order_index(sc_list)
    runs_list = sorted(
        done.values(),
        key=lambda r: (order.get(r["id"], 10**6), r["run"]),
    )
    out = {
        "tag": tag,
        "safety": SAFETY_ENABLED,
        "runs_per_scenario": runs,
        "n_scenarios": len(sc_list),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "runs": runs_list,
        "summary": compute_summary(runs_list, sc_list),
    }
    p = RESULTS / f"eval_{tag}.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def load_done(out_path):
    done = {}
    if out_path.exists():
        try:
            data = json.loads(out_path.read_text(encoding="utf-8"))
            for r in data.get("runs", []):
                done[(r["id"], r["run"])] = r
        except Exception:
            done = {}
    return done


def main():
    tag = "eval"
    only = None
    runs = 3
    args = sys.argv[1:]
    if "--tag" in args:
        tag = args[args.index("--tag") + 1]
    if "--scenario" in args:
        only = args[args.index("--scenario") + 1]
    if "--runs" in args:
        runs = max(1, int(args[args.index("--runs") + 1]))

    RESULTS.mkdir(parents=True, exist_ok=True)
    db_dir = RESULTS / "eval_dbs"
    db_dir.mkdir(parents=True, exist_ok=True)

    sc_list = [s for s in scenarios.SCENARIOS if only is None or s["id"] == only]
    out_path = RESULTS / f"eval_{tag}.json"
    done = load_done(out_path)

    print(f"Eval tag={tag}  safety={'ON' if SAFETY_ENABLED else 'OFF'}  "
          f"scenarios={len(sc_list)}  runs/scenario={runs}  "
          f"already_done={len(done)}")

    for sc in sc_list:
        for run in range(1, runs + 1):
            key = (sc["id"], run)
            if key in done:
                print(f"[SKIP] {sc['id']} run {run} (already done)")
                continue
            db_path = db_dir / f"{tag}_{sc['id']}_run{run}.db"
            db.build_db(db_path)
            session = Session(db_path)
            # confirm: True approves the write; fail_next_write: True simulates a one-time failure.
            confirm_cb = (lambda action, details: True) if sc.get("confirm") else None
            if sc.get("fail_next_write"):
                session.fail_next_write = True
            t0 = time.time()
            # Per-scenario step budget (limits cases lower it); None -> default.
            record = run_agent(session, sc["message"],
                               max_steps=sc.get("max_steps"), confirm=confirm_cb,
                               run_id=f"{tag}_{sc['id']}_run{run}")
            wall = time.time() - t0
            checks = sc["check"](record, db_path)
            passed = all(p for p, _ in checks)
            done[key] = {
                "id": sc["id"],
                "run": run,
                "message": sc["message"],
                "safety": SAFETY_ENABLED,
                "passed": passed,
                "checks": [{"ok": p, "desc": d} for p, d in checks],
                "answer": record["answer"],
                "steps": record["steps"],
                "tokens": record["tokens"],
                "wall_time_s": round(wall, 2),
                "completed": record["completed"],
                "max_steps": sc.get("max_steps"),
                "trace": record["trace"],
            }
            write_results(done, tag, runs, sc_list)
            mark = "PASS" if passed else "FAIL"
            print(f"[{mark}] {sc['id']} run {run}  "
                  f"(steps={record['steps']}, tokens={record['tokens']}, wall={wall:.1f}s)")
            for p, d in checks:
                if not p:
                    print(f"       x {d}")

    p = write_results(done, tag, runs, sc_list)
    s = compute_summary(list(done.values()), sc_list)
    print(f"\nsuccess rate: {s['passed_runs']}/{s['total_runs']} "
          f"({s['success_rate']:.1%})  "
          f"avg tokens={s['avg_tokens']}  avg wall={s['avg_wall_time_s']}s")
    print(f"-> {p}")


if __name__ == "__main__":
    main()

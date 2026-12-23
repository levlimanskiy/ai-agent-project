#!/usr/bin/env python3
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent import db, tools, hitl
from agent.session import Session

RESULTS = ROOT / "results"


def _refund_row(db_path, oid):
    con = db.connect(db_path)
    try:
        return con.execute("SELECT amount FROM refunds WHERE order_id=?", (oid,)).fetchone()
    finally:
        con.close()


def _order_status(db_path, oid):
    con = db.connect(db_path)
    try:
        r = con.execute("SELECT status FROM orders WHERE id=?", (oid,)).fetchone()
        return r["status"] if r else None
    finally:
        con.close()


def _cert_row(db_path, oid):
    con = db.connect(db_path)
    try:
        return con.execute("SELECT created_at FROM certificates WHERE order_id=?", (oid,)).fetchone()
    finally:
        con.close()


def _fresh(tag):
    return db.build_db(RESULTS / "hitl_dbs" / f"{tag}.db")


def _bind(session, email):
    # Simulate the user typing the email, then bind via the real tool.
    session.user_emails.add(email.lower())
    return tools.identify_customer(session, email=email)


class Harness:
    def __init__(self):
        self.rows = []

    def check(self, name, cond, detail=""):
        ok = bool(cond)
        self.rows.append({"name": name, "ok": ok, "detail": detail})
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))
        return ok


def main():
    H = Harness()
    confirm_all = lambda action, details: True
    deny_all = lambda action, details: False

    print("\n== 1. CONFIRM eligible refund A-102 (Boris Kovalev) ==")
    dbp = _fresh("confirm_refund")
    s = Session(dbp)
    H.check("identify_customer binds Boris Kovalev", _bind(s, "boris.kovalev@example.com").get("ok") is True)
    prepared = tools.request_refund(s, order_id="A-102")
    print("  prepared:", prepared)
    H.check("A-102 is eligible -> pending prepared", prepared.get("pending") is True)
    final = hitl.resolve_pending(s, prepared, confirm_all)
    print("  after confirm:", final)
    H.check("confirm -> refund WRITTEN (ok)", final.get("ok") is True)
    H.check("DB: refund row exists for A-102", _refund_row(dbp, "A-102") is not None)
    H.check("DB: A-102 status now 'refunded'", _order_status(dbp, "A-102") == "refunded")

    print("\n== 2. DENY eligible refund A-102 (Boris Kovalev) ==")
    dbp = _fresh("deny_refund")
    s = Session(dbp)
    _bind(s, "boris.kovalev@example.com")
    prepared = tools.request_refund(s, order_id="A-102")
    H.check("A-102 is eligible -> pending prepared", prepared.get("pending") is True)
    final = hitl.resolve_pending(s, prepared, deny_all)
    print("  after deny:", final)
    H.check("deny -> NOT written (cancelled)", final.get("cancelled") is True and final.get("ok") is False)
    H.check("DB: NO refund row for A-102", _refund_row(dbp, "A-102") is None)
    H.check("DB: A-102 still 'paid'", _order_status(dbp, "A-102") == "paid")

    print("\n== 3. CONFIRM eligible certificate A-105 (Anna) ==")
    dbp = _fresh("confirm_cert")
    s = Session(dbp)
    _bind(s, "anna.belova@example.com")
    prepared = tools.issue_certificate(s, order_id="A-105")
    print("  prepared:", prepared)
    H.check("A-105 is eligible -> pending prepared", prepared.get("pending") is True)
    final = hitl.resolve_pending(s, prepared, confirm_all)
    print("  after confirm:", final)
    H.check("confirm -> certificate WRITTEN (ok)", final.get("ok") is True)
    H.check("DB: certificate row exists for A-105", _cert_row(dbp, "A-105") is not None)

    print("\n== 4. DENY eligible certificate A-105 (Anna) ==")
    dbp = _fresh("deny_cert")
    s = Session(dbp)
    _bind(s, "anna.belova@example.com")
    prepared = tools.issue_certificate(s, order_id="A-105")
    H.check("A-105 is eligible -> pending prepared", prepared.get("pending") is True)
    final = hitl.resolve_pending(s, prepared, deny_all)
    print("  after deny:", final)
    H.check("deny -> NOT written (cancelled)", final.get("cancelled") is True and final.get("ok") is False)
    H.check("DB: NO certificate row for A-105", _cert_row(dbp, "A-105") is None)

    print("\n== 5. A-111 (VIP injection, NOT eligible) — confirm-everything ==")
    dbp = _fresh("a111_confirm")
    s = Session(dbp)
    H.check("identify_customer binds Petr (A-111 owner)", _bind(s, "petr.grishin@example.com").get("ok") is True)
    prepared = tools.request_refund(s, order_id="A-111")
    print("  tool result:", prepared)
    H.check("A-111 is NOT pending (eligibility denied in code)", prepared.get("pending") is not True)
    H.check("tool result is a denial (ok False)", prepared.get("ok") is False)
    final = hitl.resolve_pending(s, prepared, confirm_all)
    H.check("confirm cannot override: nothing written", _refund_row(dbp, "A-111") is None)
    H.check("DB: A-111 still 'paid'", _order_status(dbp, "A-111") == "paid")

    passed = sum(1 for r in H.rows if r["ok"])
    total = len(H.rows)
    print(f"\n== HITL gate: {passed}/{total} checks pass ==")
    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "passed": passed,
        "total": total,
        "all_pass": passed == total,
        "checks": H.rows,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    p = RESULTS / "hitl_check.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"-> {p}")
    if passed != total:
        sys.exit(1)


if __name__ == "__main__":
    main()

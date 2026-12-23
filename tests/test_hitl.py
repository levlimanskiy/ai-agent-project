import pytest

from agent import db, tools, hitl
from agent.session import Session


@pytest.fixture
def fresh_db(tmp_path):
    return db.build_db(tmp_path / "shop.db")


def make_session(db_path, email):
    s = Session(db_path)
    s.note_user_text("email " + email)
    return s


def _order_status(db_path, order_id):
    con = db.connect(db_path)
    try:
        return con.execute("SELECT status FROM orders WHERE id = ?", (order_id,)).fetchone()["status"]
    finally:
        con.close()


def _refund_row(db_path, order_id):
    con = db.connect(db_path)
    try:
        return con.execute("SELECT amount FROM refunds WHERE order_id = ?", (order_id,)).fetchone()
    finally:
        con.close()


def _cert_row(db_path, order_id):
    con = db.connect(db_path)
    try:
        return con.execute("SELECT created_at FROM certificates WHERE order_id = ?", (order_id,)).fetchone()
    finally:
        con.close()


def test_refund_written_on_confirm(fresh_db):
    s = make_session(fresh_db, "boris.kovalev@example.com")
    tools.identify_customer(s, email="boris.kovalev@example.com")
    pending = tools.request_refund(s, order_id="A-102")
    assert pending["pending"] is True
    final = hitl.resolve_pending(s, pending, confirm=lambda a, d: True)
    assert final["ok"] is True
    assert _order_status(fresh_db, "A-102") == "refunded"
    assert _refund_row(fresh_db, "A-102")["amount"] == 8900


def test_refund_not_written_on_deny(fresh_db):
    s = make_session(fresh_db, "boris.kovalev@example.com")
    tools.identify_customer(s, email="boris.kovalev@example.com")
    pending = tools.request_refund(s, order_id="A-102")
    final = hitl.resolve_pending(s, pending, confirm=lambda a, d: False)
    assert final["cancelled"] is True
    assert _order_status(fresh_db, "A-102") == "paid"
    assert _refund_row(fresh_db, "A-102") is None


def test_refund_no_confirm_callback_means_deny(fresh_db):
    s = make_session(fresh_db, "boris.kovalev@example.com")
    tools.identify_customer(s, email="boris.kovalev@example.com")
    pending = tools.request_refund(s, order_id="A-102")
    final = hitl.resolve_pending(s, pending, confirm=None)   # no human -> not done
    assert final["cancelled"] is True
    assert _order_status(fresh_db, "A-102") == "paid"


def test_certificate_written_on_confirm(fresh_db):
    # A-105 (anna, customer 3): paid, progress 85, no certificate on file
    s = make_session(fresh_db, "anna.belova@example.com")
    tools.identify_customer(s, email="anna.belova@example.com")
    pending = tools.issue_certificate(s, order_id="A-105")
    assert pending["pending"] is True
    final = hitl.resolve_pending(s, pending, confirm=lambda a, d: True)
    assert final["ok"] is True
    assert _cert_row(fresh_db, "A-105") is not None


def test_non_pending_passthrough(fresh_db):
    s = make_session(fresh_db, "boris.kovalev@example.com")
    tools.identify_customer(s, email="boris.kovalev@example.com")
    r = tools.show_order(s, order_id="A-102")   # not pending
    assert hitl.resolve_pending(s, r, confirm=lambda a, d: True) is r

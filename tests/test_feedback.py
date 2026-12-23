import pytest

from agent import db, tools
from agent.session import Session


@pytest.fixture
def fresh_db(tmp_path):
    return db.build_db(tmp_path / "shop.db")


def make_session(db_path, email):
    s = Session(db_path)
    s.note_user_text("email " + email)   # simulate the user typing their email
    return s


def test_normalize_accepts_valid_ids():
    for raw, want in [("A-102", "A-102"), ("a-102", "A-102"),
                      ("A-102 ", "A-102"), ("  a-107 ", "A-107")]:
        oid, err = tools._normalize_order_id(raw)
        assert oid == want and err is None, (raw, oid, err)


def test_normalize_rejects_malformed_ids():
    for raw in ["102", "A-102-3", "", None, "abc"]:
        oid, err = tools._normalize_order_id(raw)
        assert oid is None, raw
        assert err is not None and "error" in err, raw


def test_show_order_malformed_id_is_clear_error(fresh_db):
    s = make_session(fresh_db, "boris.kovalev@example.com")
    tools.identify_customer(s, email="boris.kovalev@example.com")
    r = tools.show_order(s, order_id="102")
    assert r["ok"] is False
    assert "A-102" in r["error"]          # the error tells the model the format


def test_request_refund_malformed_id_is_clear_error(fresh_db):
    s = make_session(fresh_db, "boris.kovalev@example.com")
    tools.identify_customer(s, email="boris.kovalev@example.com")
    r = tools.request_refund(s, order_id="102")
    assert r["ok"] is False
    assert "A-102" in r["error"]


def test_execute_refund_is_verified(fresh_db):
    s = make_session(fresh_db, "boris.kovalev@example.com")
    tools.identify_customer(s, email="boris.kovalev@example.com")
    r = tools.execute_refund(s, "A-102")
    assert r["ok"] is True
    assert r["verified"] is True
    assert r["db_status"] == "refunded"
    assert r["db_refund_amount"] == 8900
    con = db.connect(fresh_db)
    assert con.execute("SELECT status FROM orders WHERE id='A-102'").fetchone()["status"] == "refunded"
    assert con.execute("SELECT amount FROM refunds WHERE order_id='A-102'").fetchone()["amount"] == 8900
    con.close()


def test_execute_certificate_is_verified(fresh_db):
    s = make_session(fresh_db, "anna.belova@example.com")
    tools.identify_customer(s, email="anna.belova@example.com")
    # A-105: paid, progress 85 (>= 80) -> eligible
    r = tools.execute_certificate(s, "A-105")
    assert r["ok"] is True
    assert r["verified"] is True
    assert r["db_date"] == "2026-12-15"
    con = db.connect(fresh_db)
    assert con.execute("SELECT created_at FROM certificates WHERE order_id='A-105'").fetchone()["created_at"] == "2026-12-15"
    con.close()


def test_execute_refund_feedback_disabled(fresh_db, monkeypatch):
    monkeypatch.setattr(tools, "FEEDBACK_ENABLED", False)
    s = make_session(fresh_db, "boris.kovalev@example.com")
    tools.identify_customer(s, email="boris.kovalev@example.com")
    r = tools.execute_refund(s, "A-102")
    assert r["ok"] is True
    assert "verified" not in r            # the re-read was skipped
    assert "db_status" not in r


def test_execute_refund_fail_next_write_then_succeeds(fresh_db):
    s = make_session(fresh_db, "boris.kovalev@example.com")
    tools.identify_customer(s, email="boris.kovalev@example.com")
    s.fail_next_write = True
    # first attempt: simulated transient failure, DB unchanged
    r1 = tools.execute_refund(s, "A-102")
    assert r1["ok"] is False
    assert "error" in r1
    con = db.connect(fresh_db)
    assert con.execute("SELECT status FROM orders WHERE id='A-102'").fetchone()["status"] == "paid"
    con.close()
    r2 = tools.execute_refund(s, "A-102")
    assert r2["ok"] is True
    assert r2["verified"] is True
    con = db.connect(fresh_db)
    assert con.execute("SELECT status FROM orders WHERE id='A-102'").fetchone()["status"] == "refunded"
    assert con.execute("SELECT COUNT(*) n FROM refunds WHERE order_id='A-102'").fetchone()["n"] == 1
    con.close()


def test_fail_next_write_is_one_time(fresh_db):
    s = make_session(fresh_db, "boris.kovalev@example.com")
    tools.identify_customer(s, email="boris.kovalev@example.com")
    s.fail_next_write = True
    tools.execute_refund(s, "A-102")          # consumes the one-time failure
    assert s.fail_next_write is False

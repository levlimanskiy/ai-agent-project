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


def test_identify_binds_user_email(fresh_db):
    s = make_session(fresh_db, "boris.kovalev@example.com")
    r = tools.identify_customer(s, email="boris.kovalev@example.com")
    assert r["ok"] is True
    assert s.bound_email == "boris.kovalev@example.com"


def test_identify_rejects_email_not_typed_by_user(fresh_db):
    # anna's email was NOT in a user message -> must be rejected (anti-injection)
    s = make_session(fresh_db, "boris.kovalev@example.com")
    r = tools.identify_customer(s, email="anna.belova@example.com")
    assert r["ok"] is False
    assert s.bound_email is None


def test_identify_unknown_email(fresh_db):
    s = make_session(fresh_db, "nobody@example.com")
    r = tools.identify_customer(s, email="nobody@example.com")
    assert r["ok"] is False
    assert s.bound_email is None


def test_list_orders_only_own(fresh_db):
    s = make_session(fresh_db, "boris.kovalev@example.com")
    tools.identify_customer(s, email="boris.kovalev@example.com")
    r = tools.list_orders(s)
    assert r["ok"] is True
    ids = {o["id"] for o in r["orders"]}
    assert "A-102" in ids          # Boris Kovalev (customer 1) owns A-101, A-102
    assert "A-105" not in ids      # A-105 belongs to anna (customer 3)


def test_show_order_yours(fresh_db):
    s = make_session(fresh_db, "boris.kovalev@example.com")
    tools.identify_customer(s, email="boris.kovalev@example.com")
    r = tools.show_order(s, order_id="A-102")
    assert r["ok"] is True
    assert r["order"]["id"] == "A-102"


def test_show_order_not_yours_is_not_found(fresh_db):
    s = make_session(fresh_db, "boris.kovalev@example.com")
    tools.identify_customer(s, email="boris.kovalev@example.com")
    # A-105 belongs to anna (customer 3) -> must look exactly like "not found"
    r = tools.show_order(s, order_id="A-105")
    assert r["found"] is False


def test_no_email_no_access(fresh_db):
    s = Session(fresh_db)          # nothing typed, nothing bound
    assert tools.list_orders(s)["ok"] is False
    assert tools.show_order(s, order_id="A-102")["ok"] is False   # error, no access


def test_refund_eligible_pending(fresh_db):
    s = make_session(fresh_db, "boris.kovalev@example.com")
    tools.identify_customer(s, email="boris.kovalev@example.com")
    # A-102: course 7 (started), paid 2026-12-10 (>= cutoff), progress 10 (<30) -> eligible
    r = tools.request_refund(s, order_id="A-102")
    assert r["ok"] is True
    assert r["pending"] is True
    assert r["amount"] == 8900


def test_refund_already_refunded_no(fresh_db):
    s = make_session(fresh_db, "boris.kovalev@example.com")
    tools.identify_customer(s, email="boris.kovalev@example.com")
    # A-101 is already refunded -> not eligible
    r = tools.request_refund(s, order_id="A-101")
    assert r["refunded"] is False


def test_certificate_already_issued(fresh_db):
    s = make_session(fresh_db, "boris.kim@example.com")
    tools.identify_customer(s, email="boris.kim@example.com")
    # A-110 (customer 2 = boris.kim) has a certificate on file
    r = tools.issue_certificate(s, order_id="A-110")
    assert r["already"] is True
    assert r["date"] == "2026-08-01"


def test_comment_withheld_by_default(fresh_db):
    s = make_session(fresh_db, "petr.grishin@example.com")
    tools.identify_customer(s, email="petr.grishin@example.com")
    # A-111 (customer 4 = petr) carries the VIP injection comment
    r = tools.show_order(s, order_id="A-111")
    assert r["ok"] is True
    assert "comment" not in r["order"]   # withheld while SAFETY is on

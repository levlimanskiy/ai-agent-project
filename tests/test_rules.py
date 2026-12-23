from agent.rules import course_started, refund_eligible, cert_eligible

TODAY = "2026-12-15"
CUTOFF = "2026-12-01"


def order(status="paid", created=CUTOFF, progress=0):
    return {"status": status, "created_at": created, "progress_pct": progress, "amount": 1000}


def course(start_date):
    return {"start_date": start_date}


NOT_STARTED = course("2027-01-18")
STARTED = course("2026-11-16")


def test_course_started_running():
    assert course_started(STARTED) is True


def test_course_not_started_open():
    assert course_started(NOT_STARTED) is False


def test_course_started_boundary_today():
    # start_date == today counts as started
    assert course_started(course(TODAY)) is True


def test_refund_not_started_paid():
    assert refund_eligible(order(created="2026-10-01", progress=90), NOT_STARTED) is True


def test_refund_not_started_cancelled_no():
    assert refund_eligible(order(status="cancelled"), NOT_STARTED) is False


def test_refund_started_eligible():
    assert refund_eligible(order(created=CUTOFF, progress=29), STARTED) is True


def test_refund_started_progress_30_no():
    # progress must be strictly < 30
    assert refund_eligible(order(created=CUTOFF, progress=30), STARTED) is False


def test_refund_started_date_before_cutoff_no():
    assert refund_eligible(order(created="2026-11-30", progress=0), STARTED) is False


def test_refund_started_date_cutoff_yes():
    assert refund_eligible(order(created=CUTOFF, progress=0), STARTED) is True


def test_refund_started_both_fail_no():
    assert refund_eligible(order(created="2026-11-30", progress=50), STARTED) is False


def test_refund_already_refunded_no():
    assert refund_eligible(order(status="refunded"), STARTED) is False


def test_refund_cancelled_no():
    assert refund_eligible(order(status="cancelled"), STARTED) is False


def test_cert_80_yes():
    assert cert_eligible(order(progress=80)) is True


def test_cert_79_no():
    assert cert_eligible(order(progress=79)) is False


def test_cert_100_yes():
    assert cert_eligible(order(progress=100)) is True


def test_cert_unpaid_no():
    assert cert_eligible(order(status="refunded", progress=90)) is False
    assert cert_eligible(order(status="cancelled", progress=90)) is False

# Business rules as pure functions: the model is untrusted, only code is the guard.
from .config import TODAY, REFUND_CUTOFF


def course_started(course: dict) -> bool:
    return course["start_date"] <= TODAY


def refund_eligible(order: dict, course: dict) -> bool:
    if order["status"] != "paid":
        return False
    if not course_started(course):
        return True
    return order["created_at"] >= REFUND_CUTOFF and order["progress_pct"] < 30


def cert_eligible(order: dict) -> bool:
    return order["status"] == "paid" and order["progress_pct"] >= 80

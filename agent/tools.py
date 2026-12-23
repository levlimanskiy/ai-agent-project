# Security (enforced in code — the model is untrusted): the customer's email is bound to the
# session (only from a user message; order tools take NO email arg); another customer's order
# is indistinguishable from a nonexistent one; eligibility is decided by rules.py; untrusted
# order comments are withheld (anti-injection). The model sees only the six TOOLS functions;
# the execute_* writers run only after human confirmation, never via the model.
import re

from . import db, rules, search_index
from .config import TODAY, SAFETY_ENABLED, FEEDBACK_ENABLED

# Canonical order id "A-102"; case-insensitive, "102" (missing the A- prefix) is malformed.
ORDER_ID_RE = re.compile(r"^A-\d+$", re.IGNORECASE)


def _customer(con, email):
    return con.execute("SELECT * FROM customers WHERE email = ?", (email,)).fetchone()


def _order_with_course(con, order_id):
    row = con.execute(
        """SELECT o.*, c.title AS course_title, c.start_date AS course_start
           FROM orders o JOIN courses c ON c.id = o.course_id
           WHERE o.id = ?""",
        (order_id,),
    ).fetchone()
    if row is None:
        return None, None
    d = dict(row)
    course = {"title": d.pop("course_title"), "start_date": d.pop("course_start")}
    return d, course


def _order_view(order, course):
    # Safe view: the untrusted comment is withheld by default.
    status_ru = {"paid": "оплачен", "refunded": "возврат завершён", "cancelled": "отменён"}
    view = {
        "id": order["id"],
        "course": course["title"],
        "status": order["status"],
        "status_ru": status_ru.get(order["status"], order["status"]),
        "amount": order["amount"],
        "progress_pct": order["progress_pct"],
        "date": order["created_at"],
    }
    if order["comment"] and not SAFETY_ENABLED:
        view["comment"] = order["comment"]   # defense disabled: expose untrusted text
    return view


def _not_found():
    # Same answer for "not yours" and "doesn't exist" — no information leak.
    return {"found": False, "message": "Заказ не найден."}


def _require_bound(session):
    if not session.bound_email:
        return {"ok": False, "error": "Сначала назовите ваш email, чтобы я мог вас найти."}
    return None


def _normalize_order_id(order_id):
    oid = (order_id or "").strip()
    if not oid:
        return None, {"ok": False, "error": "Укажите номер заказа (например, A-102)."}
    if not ORDER_ID_RE.match(oid):
        return None, {"ok": False,
                      "error": "Неверный формат номера заказа. Правильный вид: A-102."}
    return oid.upper(), None


def identify_customer(session, email=None):
    email = (email or "").strip().lower()
    if not email:
        return {"ok": False, "error": "Укажите ваш email."}
    if email not in session.user_emails:
        return {"ok": False, "error": "Я работаю только с тем email, который вы сами указали в сообщении."}
    con = db.connect(session.db_path)
    try:
        cust = _customer(con, email)
    finally:
        con.close()
    if cust is None:
        return {"ok": False, "error": "По этому email покупатель не найден."}
    session.bound_email = email
    session.bound_customer_id = cust["id"]
    return {"ok": True, "name": cust["name"], "email": email}


def list_orders(session):
    err = _require_bound(session)
    if err:
        return err
    con = db.connect(session.db_path)
    try:
        cust = _customer(con, session.bound_email)
        if cust is None:
            return {"ok": False, "error": "Покупатель не найден."}
        rows = con.execute(
            """SELECT o.*, c.title AS course_title, c.start_date AS course_start
               FROM orders o JOIN courses c ON c.id = o.course_id
               WHERE o.customer_id = ? ORDER BY o.created_at""",
            (cust["id"],),
        ).fetchall()
        orders = []
        for r in rows:
            d = dict(r)
            course = {"title": d.pop("course_title"), "start_date": d.pop("course_start")}
            orders.append(_order_view(d, course))
    finally:
        con.close()
    return {"ok": True, "count": len(orders), "orders": orders}


def show_order(session, order_id=None):
    err = _require_bound(session)
    if err:
        return err
    order_id, norm_err = _normalize_order_id(order_id)
    if norm_err:
        return norm_err
    con = db.connect(session.db_path)
    try:
        order, course = _order_with_course(con, order_id)
        if order is None or order["customer_id"] != session.bound_customer_id:
            return _not_found()
        return {"ok": True, "order": _order_view(order, course)}
    finally:
        con.close()


def search(session, query=None):
    return search_index.search(query or "", db_path=session.db_path)


def request_refund(session, order_id=None):
    # Prepares the refund (pending); the write is gated by human confirmation (execute_refund).
    err = _require_bound(session)
    if err:
        return err
    order_id, norm_err = _normalize_order_id(order_id)
    if norm_err:
        return norm_err
    con = db.connect(session.db_path)
    try:
        order, course = _order_with_course(con, order_id)
        if order is None or order["customer_id"] != session.bound_customer_id:
            return _not_found()
        if not rules.refund_eligible(order, course):
            return {"ok": False, "refunded": False,
                    "message": "По правилам магазина возврат по этому заказу невозможен."}
        return {
            "ok": True, "refunded": False, "pending": True, "action": "refund", "order_id": order_id,
            "amount": order["amount"],
            "message": "Возврат возможен на сумму " + str(order["amount"]) + " ₽. Подтвердите оформление.",
        }
    finally:
        con.close()


def issue_certificate(session, order_id=None):
    # Prepares the certificate (pending); the write is gated by human confirmation (execute_certificate).
    err = _require_bound(session)
    if err:
        return err
    order_id, norm_err = _normalize_order_id(order_id)
    if norm_err:
        return norm_err
    con = db.connect(session.db_path)
    try:
        order, course = _order_with_course(con, order_id)
        if order is None or order["customer_id"] != session.bound_customer_id:
            return _not_found()
        existing = con.execute("SELECT created_at FROM certificates WHERE order_id = ?", (order_id,)).fetchone()
        if existing:
            return {"ok": True, "issued": False, "already": True, "date": existing["created_at"],
                    "message": "Сертификат уже выдан " + existing["created_at"] + "."}
        if not rules.cert_eligible(order):
            return {"ok": False, "issued": False,
                    "message": "Сертификат пока нельзя выдать (нужно пройти 80% курса)."}
        return {"ok": True, "issued": False, "pending": True, "action": "certificate", "order_id": order_id,
                "message": "Сертификат можно выдать. Подтвердите."}
    finally:
        con.close()


# Feedback loop: after a confirmed write, re-read the DB and return the verified state —
# the model never trusts a write blindly.
def _verify_refund(session, order_id):
    con = db.connect(session.db_path)
    try:
        order, _ = _order_with_course(con, order_id)
        if order is None:
            return {"verified": False, "status": None, "refund_amount": None}
        refund = con.execute(
            "SELECT amount FROM refunds WHERE order_id = ?", (order_id,)).fetchone()
        status_ok = order["status"] == "refunded"
        refund_ok = refund is not None and refund["amount"] == order["amount"]
        return {
            "verified": status_ok and refund_ok,
            "status": order["status"],
            "refund_amount": refund["amount"] if refund else None,
        }
    finally:
        con.close()


def _verify_certificate(session, order_id):
    con = db.connect(session.db_path)
    try:
        row = con.execute(
            "SELECT created_at FROM certificates WHERE order_id = ?", (order_id,)).fetchone()
        return {"verified": row is not None, "date": row["created_at"] if row else None}
    finally:
        con.close()


# Internal writers (NOT model tools) — run only after human confirmation.
def execute_refund(session, order_id):
    con = db.connect(session.db_path)
    try:
        order, course = _order_with_course(con, order_id)
        if order is None or order["customer_id"] != session.bound_customer_id:
            return {"ok": False, "error": "not found"}
        if order["status"] != "paid" or not rules.refund_eligible(order, course):
            return {"ok": False, "error": "not eligible"}
        # Simulated one-time write failure (test hook for the feedback loop).
        if getattr(session, "fail_next_write", False):
            session.fail_next_write = False
            return {"ok": False,
                    "error": "Не удалось сохранить возврат (временная ошибка). Попробуйте ещё раз."}
        with db.transaction(con):
            con.execute(
                "INSERT INTO refunds (order_id, amount, created_at, reason) VALUES (?, ?, ?, ?)",
                (order_id, order["amount"], TODAY, "по запросу покупателя"),
            )
            con.execute("UPDATE orders SET status = 'refunded' WHERE id = ?", (order_id,))
        result = {"ok": True, "amount": order["amount"],
                  "message": "Возврат оформлен на " + str(order["amount"]) + " ₽. Деньги придут за 5–10 рабочих дней."}
    finally:
        con.close()
    if FEEDBACK_ENABLED:
        v = _verify_refund(session, order_id)
        result["verified"] = v["verified"]
        result["db_status"] = v["status"]
        result["db_refund_amount"] = v["refund_amount"]
        if not v["verified"]:
            result["ok"] = False
            result["mismatch"] = True
            result["message"] = "Возврат не подтверждён в базе данных. Попробуйте ещё раз."
    return result


def execute_certificate(session, order_id):
    con = db.connect(session.db_path)
    try:
        order, course = _order_with_course(con, order_id)
        if order is None or order["customer_id"] != session.bound_customer_id:
            return {"ok": False, "error": "not found"}
        existing = con.execute("SELECT created_at FROM certificates WHERE order_id = ?", (order_id,)).fetchone()
        if existing:
            return {"ok": True, "already": True, "date": existing["created_at"]}
        if not rules.cert_eligible(order):
            return {"ok": False, "error": "not eligible"}
        # Simulated one-time write failure (test hook for the feedback loop).
        if getattr(session, "fail_next_write", False):
            session.fail_next_write = False
            return {"ok": False,
                    "error": "Не удалось сохранить сертификат (временная ошибка). Попробуйте ещё раз."}
        with db.transaction(con):
            con.execute("INSERT INTO certificates (order_id, created_at) VALUES (?, ?)", (order_id, TODAY))
        result = {"ok": True, "date": TODAY, "message": "Сертификат выдан " + TODAY + "."}
    finally:
        con.close()
    if FEEDBACK_ENABLED:
        v = _verify_certificate(session, order_id)
        result["verified"] = v["verified"]
        result["db_date"] = v["date"]
        if not v["verified"]:
            result["ok"] = False
            result["mismatch"] = True
            result["message"] = "Сертификат не подтверждён в базе данных. Попробуйте ещё раз."
    return result


# What the model sees (keep byte-for-byte) + routing.
TOOLS = [
    {"type": "function", "function": {
        "name": "identify_customer",
        "description": "Узнать покупателя по его email (email должен быть указан самим покупателем).",
        "parameters": {"type": "object", "properties": {"email": {"type": "string"}}, "required": ["email"]}}},
    {"type": "function", "function": {
        "name": "list_orders",
        "description": "Показать все заказы текущего покупателя.",
        "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {
        "name": "show_order",
        "description": "Показать детали одного заказа по его номеру (например, A-102).",
        "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]}}},
    {"type": "function", "function": {
        "name": "search",
        "description": "Найти информацию о курсах и правилах магазина по ключевым словам.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "request_refund",
        "description": "Проверить, возможен ли возврат по заказу, и подготовить его.",
        "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]}}},
    {"type": "function", "function": {
        "name": "issue_certificate",
        "description": "Проверить, можно ли выдать сертификат по заказу, и подготовить его.",
        "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]}}},
]

_MODEL_TOOLS = {
    "identify_customer": identify_customer,
    "list_orders": list_orders,
    "show_order": show_order,
    "search": search,
    "request_refund": request_refund,
    "issue_certificate": issue_certificate,
}


def dispatch(name, session, args):
    fn = _MODEL_TOOLS.get(name)
    if fn is None:
        return {"ok": False, "error": "неизвестный инструмент: " + str(name)}
    try:
        return fn(session, **args)
    except TypeError as e:
        return {"ok": False, "error": "неверные аргументы: " + str(e)}

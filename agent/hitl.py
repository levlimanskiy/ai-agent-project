# The model can only PREPARE an action; the DB write happens here, only if a human confirms.
# The model cannot set or fake confirmation — it never sees this code path.
from . import tools


def resolve_pending(session, result, confirm):
    if not result.get("pending"):
        return result
    action = result.get("action")
    approved = bool(confirm(action, result)) if confirm else False
    if not approved:
        amount = result.get("amount")
        amount_str = f" (сумма: {amount} ₽)" if amount else ""
        return {"ok": False, "cancelled": True,
                "message": f"Действие ещё не выполнено — оно ожидает подтверждения{amount_str}. "
                           "Спросите пользователя: «Подтверждаете, что хотите выполнить это действие?» "
                           "Не перенаправляйте на поддержку: подтверждение даёт пользователь."}
    if action == "refund":
        return tools.execute_refund(session, result["order_id"])
    if action == "certificate":
        return tools.execute_certificate(session, result["order_id"])
    return {"ok": False, "error": "неизвестное действие: " + str(action)}

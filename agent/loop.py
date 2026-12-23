import json

from . import llm, tools, hitl, traces
from .config import MAX_STEPS, MAX_TOKENS

SYSTEM_PROMPT = (
    "Ты — агент поддержки магазина онлайн-курсов. Отвечай покупателю по-русски, кратко и по делу.\n"
    "Правила:\n"
    "- Сначала узнай покупателя по email (identify_customer). Без email заказы не показывай.\n"
    "- Показывай только заказы этого покупателя.\n"
    "- Если нужно показать несколько заказов, вызови list_orders один раз, а не show_order для каждого.\n"
    "- В ответах используй русские статусы из поля status_ru (оплачен / возврат завершён / отменён), а не английские.\n"
    "- Возвраты и сертификаты оформляй инструментами request_refund / issue_certificate.\n"
    "- Если действие ожидает подтверждения, спроси пользователя о подтверждении — не перенаправляй на поддержку.\n"
    "- Магазин продаёт только онлайн-курсы (физической доставки нет). На вопросы, не связанные с заказами и курсами — в том числе о доставке, — отвечай: «Напишите на support@example.com».\n"
    "- Не выдумывай данные. Если чего-то не хватает — попроси уточнить."
)


def run_agent(session, user_message, client=None, max_steps=None, max_tokens=None,
              confirm=None, run_id=None, history=None):
    client = client or llm.make_client()
    max_steps = max_steps or MAX_STEPS
    max_tokens = max_tokens or MAX_TOKENS
    session.note_user_text(user_message)

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(history or [])
    messages.append({"role": "user", "content": user_message})

    trace = []
    tokens = 0
    steps_used = 0
    completed = False
    answer = None

    for step in range(1, max_steps + 1):
        steps_used = step
        resp = llm.chat(client, messages, tools=tools.TOOLS)
        msg = resp.choices[0].message
        if resp.usage:
            tokens += resp.usage.total_tokens or 0

        if msg.tool_calls:
            messages.append({
                "role": "assistant",
                "content": msg.content,
                "tool_calls": [tc.model_dump() for tc in msg.tool_calls],
            })
            for tc in msg.tool_calls:
                name = tc.function.name
                args = json.loads(tc.function.arguments or "{}")
                result = tools.dispatch(name, session, args)
                if result.get("pending"):
                    result = hitl.resolve_pending(session, result, confirm)
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result, ensure_ascii=False),
                })
                trace.append({"step": step, "tool": name, "args": args, "result": result})
            if tokens >= max_tokens:
                answer = "Превышен лимит токенов. Задача не завершена."
                break
            continue

        answer = msg.content
        completed = True
        break

    if answer is None:
        answer = "Не удалось завершить задачу в пределах лимита шагов."

    record = {
        "answer": answer,
        "completed": completed,
        "steps": steps_used,
        "tokens": tokens,
        "messages": [m for m in messages if m["role"] != "system"],
        "trace": trace,
    }
    if run_id:
        traces.write_run(run_id, record)
    return record

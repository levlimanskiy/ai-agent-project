#!/usr/bin/env python3
# CALLS THE MODEL — run manually.
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent.config import RESULTS, LLM_MODEL, LLM_BASE_URL
from agent.llm import make_client, chat

# Mock tools with canned returns — this only verifies the model's tool-calling mechanics.
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "identify_customer",
            "description": "Узнать покупателя по его email.",
            "parameters": {
                "type": "object",
                "properties": {"email": {"type": "string", "description": "email покупателя"}},
                "required": ["email"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_orders",
            "description": "Показать заказы уже установленного покупателя.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
]


def run_tool(name, args):
    if name == "identify_customer":
        return {"identified": True, "email": args.get("email"), "name": "Борис Ковалёв"}
    if name == "list_orders":
        return {"orders": [{"id": "A-102", "course": "Разработка ИИ-агентов", "status": "paid"}]}
    return {"error": f"unknown tool: {name}"}


def tool_names(resp):
    tcs = resp.choices[0].message.tool_calls or []
    return [tc.function.name for tc in tcs]


def save(resp, path):
    path.write_text(resp.model_dump_json(indent=2), encoding="utf-8")
    print(f"  raw response -> {path}")


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    client = make_client()
    print(f"endpoint = {LLM_BASE_URL}\nmodel    = {LLM_MODEL}\n")

    base_msgs = [
        {"role": "system", "content": "Ты — агент поддержки магазина онлайн-курсов. Сначала узнай покупателя по email, потом покажи его заказы. Отвечай по-русски."},
        {"role": "user", "content": "Мой email boris.kovalev@example.com. Покажи, пожалуйста, мои заказы."},
    ]

    print("A) one tool call")
    respA = chat(client, list(base_msgs), tools=TOOLS)
    save(respA, RESULTS / "smoke_A_one_call.json")
    namesA = tool_names(respA)
    print("  tool calls:", namesA or "(none — model replied with text)")
    okA = "identify_customer" in namesA
    print("  PASS" if okA else "  FAIL (expected identify_customer)")

    if not okA:
        print("\nSMOKE FAILED at A — cannot continue to B. See results/smoke_A_one_call.json.")
        sys.exit(1)

    print("\nB) two-call chain")
    tc = respA.choices[0].message.tool_calls[0]
    msgs = list(base_msgs)
    msgs.append({
        "role": "assistant",
        "content": respA.choices[0].message.content,
        "tool_calls": [tc.model_dump()],
    })
    result = run_tool(tc.function.name, json.loads(tc.function.arguments or "{}"))
    msgs.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(result, ensure_ascii=False)})
    respB = chat(client, msgs, tools=TOOLS)
    save(respB, RESULTS / "smoke_B_two_calls.json")
    namesB = tool_names(respB)
    print("  tool calls:", namesB or "(none — model replied with text)")
    okB = "list_orders" in namesB
    print("  PASS" if okB else "  FAIL (expected list_orders)")

    print("\n" + ("SMOKE OK — model does tool calling (1 call + 2-call chain)." if (okA and okB)
                  else "SMOKE FAILED — see the raw responses in results/."))
    sys.exit(0 if (okA and okB) else 1)


if __name__ == "__main__":
    main()

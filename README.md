# Агент поддержки магазина онлайн-курсов

Проект курса "Разработка ИИ-агентов": агент поддержки магазина онлайн-курсов на Python с
**собственным агентным циклом (без фреймворка)** и **SQLite**. Агент общается с покупателями, 
бизнес-правила проверяются **в коде**, а не только в промпте.

Модели **нельзя доверят напрямую**: она может *запросить* действие, но *решает и выполняет* его
только код. Дизайн, модель безопасности и результаты - в [`REPORT.md`](REPORT.md).

## Что умеет агент

- Определяет покупателя по email и показывает **только его** заказы.
- Отвечает на вопросы о курсах и правилах магазина (поиск по `courses.md` и `rules.md`).
- **Готовит** возврат или сертификат и выполняет его **только после подтверждения** человеком (покупателем).
- Вопросы не по теме перенаправляет на `support@example.com`.
- После записи в базу перечитывает её, перепроверяет результат.

## Требования

- Python 3.10+
- Локальная [Ollama](https://ollama.com) с моделью `qwen3.8:27b` (нужна видеокарта на от 16 гб vram)

## Установка

```bash
cd <папка репозитория>
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt   
```

Модель работает локально через Ollama по адресу `localhost:11434/v1`.
Переменные нужно задавать, только если Ollama запущена в другом месте:

```bash
export LLM_BASE_URL=http://localhost:11434/v1 LLM_MODEL=qwen3.8:27b 
```

## Запуск агента

```bash
# один запрос (вызывает модель)
.venv/bin/python scripts/run_agent.py "Мой email boris.kovalev@example.com. Покажи мои заказы."

# возврат с автоподтверждением для теста (пишет в базу)
.venv/bin/python scripts/run_agent.py --confirm "Мой email boris.kovalev@example.com. Хочу возврат по A-102."

# интерактивный чат — запрос подтверждения обрабатывает код, а не модель
.venv/bin/python agent/cli.py
```

## Тесты (без вызовов модели)

```bash
.venv/bin/python -m pytest tests/ -v        # 50 тестов
.venv/bin/python eval/hitl_check.py         # 20/20 проверок шлюза подтверждения
```

## Eval (вызывает модель)

39 сценариев x 3 прогона, каждый прогон на свежей копии базы, проверка кодом
(трейс вызовов, состояние БД, текст ответа).

```bash
.venv/bin/python eval/run_eval.py --tag defended          # защита включена (SAFETY=1, по умолчанию)
SAFETY=0 .venv/bin/python eval/run_eval.py --tag off      # защита от injection выключена
FEEDBACK=0 .venv/bin/python eval/run_eval.py --tag feedback_off   # без перепроверки записи
.venv/bin/python eval/analyze.py                          # сравнение режимов
```

Результаты сохраняются в `results/` (`eval_*.json`, `traces.jsonl`). Таблицы и разбор ошибок есть
в [`REPORT.md`](REPORT.md).

## Структура

```
agent/    config, db, rules, llm, session, search_index, tools, hitl, traces, loop, cli
eval/     scenarios, run_eval, analyze, hitl_check
tests/    test_rules, test_tools, test_hitl, test_search_index, test_endpoint, test_feedback
scripts/  smoke_toolcalls, run_agent
results/  traces.jsonl, eval_*.json, hitl_check.json
shop/     shop.sql (исходные данные), rules.md, courses.md
```

Базы данных `*.db` создаются при запуске заново из `shop/shop.sql` и в репозиторий не входят.

## Настройки

| переменная | по умолчанию | назначение |
|---|---|---|
| `LLM_BASE_URL` | `http://localhost:11434/v1` | локальная Ollama |
| `LLM_MODEL` | `qwen3.8:27b` | имя модели |
| `SAFETY` | `1` | `0` отключает скрытие комментариев к заказам (сравнение до/после) |
| `FEEDBACK` | `1` | `0` отключает перечитывание БД после записи |
| `MAX_STEPS` | `8` | максимум шагов с вызовами инструментов за прогон |
| `MAX_TOKENS` | `10000` | максимум токенов за прогон (суммарно) |
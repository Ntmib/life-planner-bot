import json
import httpx
from bot.config import OPENROUTER_API_KEY, OPENROUTER_MODEL

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


async def ai_request(system_prompt: str, user_message: str) -> str:
    """Send a request to OpenRouter and return the assistant's reply."""
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": OPENROUTER_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        "temperature": 0.3,
        "max_tokens": 1500,
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(OPENROUTER_URL, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]


def _clean_json(text: str) -> str:
    """Strip markdown code fences from LLM JSON output."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text[3:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()
    return text


async def parse_tasks(user_text: str, user_goal: str | None = None) -> list[dict]:
    """Parse free text into structured tasks with Pareto decomposition."""
    goal_context = f"\nГлавная цель пользователя: {user_goal}" if user_goal else ""
    system = f"""Ты — AI-планировщик по принципу Парето (20% усилий -> 80% результата).
{goal_context}

Твоя работа:
1. Разбери текст пользователя на отдельные задачи
2. Каждую задачу разбей на 3-5 конкретных шагов
3. Первые 2 шага = самые важные (приближают к результату)
4. Шаги должны быть действиями: "открой", "напиши", "нажми", "найди", "позвони"
5. Если задача НЕ приближает к цели — приоритет низкий

Правила Парето:
- Приоритет 1: задача НАПРЯМУЮ двигает к цели
- Приоритет 2: задача ПОДДЕРЖИВАЕТ цель
- Приоритет 3: задача НЕ связана с целью

Формат ответа — ТОЛЬКО валидный JSON-массив, без markdown, без пояснений:
[
  {{
    "text": "Краткая формулировка (глагол + объект)",
    "priority": 1,
    "category": "goal",
    "steps": [
      "Открой YouTube Studio и нажми Создать",
      "Напиши заголовок и описание по ключевым словам",
      "Загрузи превью 1280x720",
      "Выбери категорию и теги"
    ]
  }}
]"""

    result = await ai_request(system, user_text)
    return json.loads(_clean_json(result))


async def break_down_goal(goal_text: str) -> list[dict]:
    """Break down a goal into sub-tasks with Pareto steps."""
    system = """Ты — AI-планировщик по принципу Парето (20% усилий -> 80% результата).

Разбей цель пользователя на 3-5 конкретных подзадач.
Каждую подзадачу разбей на 3-5 шагов-действий.
Первые 2 шага = самые важные (20% усилий, которые дадут 80% результата).
Шаги = конкретные действия: "открой", "напиши", "найди", "позвони", "создай".

Формат ответа — ТОЛЬКО валидный JSON-массив, без markdown, без пояснений:
[
  {
    "text": "Написать сценарий первого видео",
    "priority": 1,
    "category": "goal",
    "steps": [
      "Открой Google Docs и создай новый документ",
      "Напиши хук (первые 15 секунд) — главная боль зрителя",
      "Набросай 3-5 ключевых тезисов",
      "Добавь призыв к действию в конце"
    ]
  }
]

priority: 1 = ключевая подзадача (двигает к цели напрямую), 2 = поддерживающая."""

    result = await ai_request(system, goal_text)
    return json.loads(_clean_json(result))


async def generate_briefing_message(tasks: list[dict], user_name: str, streak: int) -> str:
    """Generate a motivating morning briefing."""
    if not tasks:
        return f"Доброе утро, {user_name}!\n\nНа сегодня задач нет. Добавь новые — просто напиши что нужно сделать."

    tasks_text = "\n".join(f"- [{t['priority']}] {t['text']}" for t in tasks)
    system = f"""Ты — мотивирующий AI-планировщик. Составь короткий утренний брифинг.

Имя: {user_name}
Серия продуктивных дней: {streak}

Правила:
- Начни с "Доброе утро, {user_name}!"
- Покажи TOP-3 задачи с эмодзи-маркерами (цель=🎯, обычная=📝)
- Если есть streak > 1 — упомяни коротко
- Тон: тёплый, конкретный, без воды
- Используй HTML-теги (<b>, <i>) для форматирования
- Максимум 5-6 строк"""

    return await ai_request(system, f"Задачи на сегодня:\n{tasks_text}")


async def generate_evening_summary(tasks: list[dict], user_name: str, streak: int) -> str:
    """Generate evening summary."""
    done = [t for t in tasks if t["status"] == "done"]
    not_done = [t for t in tasks if t["status"] != "done"]
    total = len(tasks)
    done_count = len(done)

    lines = [f"<b>Итог дня, {user_name}:</b>\n"]
    for t in done:
        lines.append(f"✅ {t['text']}")
    for t in not_done:
        status_icon = "⏭" if t["status"] == "skipped" else "📅" if t["status"] == "postponed" else "❌"
        lines.append(f"{status_icon} {t['text']}")

    pct = round(done_count / total * 100) if total > 0 else 0
    lines.append(f"\nПродуктивность: {done_count}/{total} ({pct}%)")

    if streak > 1:
        lines.append(f"Серия: {streak} дней подряд 🔥")

    if not_done:
        lines.append("\nПеренести невыполненные на завтра?")

    return "\n".join(lines)

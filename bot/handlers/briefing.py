import json as _json
from datetime import date

from aiogram import Router, F
from aiogram.types import CallbackQuery

from bot.db import get_tasks_for_date, get_next_pending_task
from bot.keyboards.inline import continue_kb, task_step_kb, task_action_kb
from bot.utils import progress_bar, format_task_card

router = Router()


@router.callback_query(F.data == "briefing:start")
async def on_briefing_start(callback: CallbackQuery, db_user: dict):
    """Start working — show first pending task."""
    await callback.message.edit_reply_markup(reply_markup=None)
    task = await get_next_pending_task(db_user["id"])
    if not task:
        await callback.answer("Нет задач на сегодня.", show_alert=True)
        return

    steps = task.get("steps", [])
    kb = task_step_kb(task["id"]) if steps else task_action_kb(task["id"])
    await callback.message.answer(
        format_task_card(task),
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer("Поехали!")


@router.callback_query(F.data == "briefing:edit")
async def on_briefing_edit(callback: CallbackQuery, db_user: dict):
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        "Напиши, что хочешь изменить в плане на сегодня.\n"
        "Или добавь новые задачи - просто текстом."
    )
    await callback.answer()


@router.callback_query(F.data == "tasks:show_all")
async def on_show_all_tasks(callback: CallbackQuery, db_user: dict):
    today = date.today().isoformat()
    tasks = await get_tasks_for_date(db_user["id"], today)

    if not tasks:
        await callback.answer("Задач нет.", show_alert=True)
        return

    lines = ["<b>Задачи на сегодня:</b>\n"]
    done_count = 0
    for t in tasks:
        steps = t.get("steps", [])
        if isinstance(steps, str):
            steps = _json.loads(steps) if steps else []
        total = len(steps)
        steps_done = t.get("steps_done", 0)

        if t["status"] == "done":
            lines.append(f"\u2705 {t['text']}")
            done_count += 1
        elif t["status"] == "skipped":
            lines.append(f"\u23ed {t['text']}")
        else:
            icon = "\U0001f3af" if t["priority"] == 1 else "\U0001f4cc"
            bar = f"  {progress_bar(steps_done, total)}" if total > 0 else ""
            lines.append(f"{icon} {t['text']}{bar}")

    lines.append(f"\n{progress_bar(done_count, len(tasks))}")

    has_pending = any(t["status"] == "pending" for t in tasks)
    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=continue_kb() if has_pending else None,
        parse_mode="HTML",
    )
    await callback.answer()

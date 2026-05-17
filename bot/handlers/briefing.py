from datetime import date, timedelta

from aiogram import Router, F
from aiogram.types import CallbackQuery

from bot.db import get_tasks_for_date, get_pending_tasks, get_streak

router = Router()


@router.callback_query(F.data == "briefing:start")
async def on_briefing_start(callback: CallbackQuery, db_user: dict):
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer("Поехали!")


@router.callback_query(F.data == "briefing:edit")
async def on_briefing_edit(callback: CallbackQuery, db_user: dict):
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        "Напиши, что хочешь изменить в плане на сегодня.\n"
        "Или добавь новые задачи — просто текстом."
    )
    await callback.answer()


@router.callback_query(F.data == "tasks:show_all")
async def on_show_all_tasks(callback: CallbackQuery, db_user: dict):
    today = date.today().isoformat()
    tasks = await get_tasks_for_date(db_user["id"], today)

    if not tasks:
        await callback.answer("Задач нет.", show_alert=True)
        return

    lines = ["<b>Все задачи на сегодня:</b>\n"]
    for t in tasks:
        icon = "🎯" if t["priority"] == 1 else "📝" if t["priority"] == 2 else "📋"
        status = "✅" if t["status"] == "done" else "⏭" if t["status"] == "skipped" else icon
        lines.append(f"{status} {t['text']}")

    await callback.message.edit_text("\n".join(lines), parse_mode="HTML")
    await callback.answer()

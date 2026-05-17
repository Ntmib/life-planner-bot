from datetime import date, timedelta

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, ContentType

from bot.db import (
    add_task, get_pending_tasks, get_tasks_for_date,
    update_task_status, postpone_task, get_user,
)
from bot.services.ai import parse_tasks
from bot.keyboards.inline import task_action_kb, show_all_tasks_kb
from bot.handlers.onboarding import start_onboarding

router = Router()


@router.message(F.text & ~F.text.startswith("/"))
async def on_free_text(message: Message, db_user: dict, state):
    """Handle free text input — parse into tasks."""
    from aiogram.fsm.context import FSMContext

    # Check if in FSM state (onboarding, etc.)
    current_state = await state.get_state()
    if current_state:
        return  # Let the FSM handler process it

    # If user has no goal, treat this message AS the goal (not ask again)
    if not db_user.get("goal"):
        from bot.handlers.onboarding import on_goal_received
        await state.set_state(None)  # ensure clean state
        await on_goal_received(message, db_user, state)
        return

    text = message.text.strip()
    if len(text) < 3:
        return

    try:
        parsed = await parse_tasks(text, db_user.get("goal"))
    except Exception as e:
        await message.answer(f"Не удалось распарсить задачи: {e}")
        return

    if not parsed:
        await message.answer("Не нашёл задач в твоём сообщении. Попробуй переформулировать.")
        return

    today = date.today().isoformat()
    added = []
    for t in parsed:
        task_id = await add_task(
            user_id=db_user["id"],
            text=t["text"],
            priority=t.get("priority", 2),
            category=t.get("category", "one-time"),
            scheduled_date=today,
        )
        added.append((task_id, t))

    for task_id, t in added:
        icon = "🎯" if t.get("priority") == 1 else "📝" if t.get("priority") == 2 else "📋"
        steps = t.get("steps", [])
        task_lines = [f"{icon} <b>{t['text']}</b>"]
        if steps:
            for i, step in enumerate(steps, 1):
                marker = "▸" if i <= 2 else "·"
                fmt = f"<b>{step}</b>" if i <= 2 else step
                task_lines.append(f"  {marker} {fmt}")
        await message.answer(
            "\n".join(task_lines),
            reply_markup=task_action_kb(task_id),
            parse_mode="HTML",
        )


@router.callback_query(F.data.startswith("task:done:"))
async def on_task_done(callback: CallbackQuery):
    task_id = int(callback.data.split(":")[2])
    await update_task_status(task_id, "done")
    await callback.message.edit_text(f"✅ {callback.message.text}")
    await callback.answer("Отмечено!")


@router.callback_query(F.data.startswith("task:skip:"))
async def on_task_skip(callback: CallbackQuery):
    task_id = int(callback.data.split(":")[2])
    await update_task_status(task_id, "skipped")
    await callback.message.edit_text(f"⏭ {callback.message.text}")
    await callback.answer("Пропущено.")


@router.callback_query(F.data.startswith("task:postpone:"))
async def on_task_postpone(callback: CallbackQuery):
    task_id = int(callback.data.split(":")[2])
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    await postpone_task(task_id, tomorrow)
    await callback.message.edit_text(f"📅 {callback.message.text} → завтра")
    await callback.answer("Перенесено на завтра.")


@router.message(F.text == "/tasks")
async def cmd_tasks(message: Message, db_user: dict):
    today = date.today().isoformat()
    tasks = await get_tasks_for_date(db_user["id"], today)

    if not tasks:
        await message.answer("На сегодня задач нет. Напиши что нужно сделать — я добавлю.")
        return

    lines = [f"<b>Задачи на {today}:</b>\n"]
    for t in tasks:
        if t["status"] == "done":
            lines.append(f"✅ {t['text']}")
        elif t["status"] == "skipped":
            lines.append(f"⏭ {t['text']}")
        else:
            lines.append(f"⬜ {t['text']}")

    done = sum(1 for t in tasks if t["status"] == "done")
    lines.append(f"\nВыполнено: {done}/{len(tasks)}")
    await message.answer("\n".join(lines), parse_mode="HTML")

    # Show buttons for pending tasks
    pending = [t for t in tasks if t["status"] == "pending"]
    for t in pending:
        await message.answer(t["text"], reply_markup=task_action_kb(t["id"]))


@router.message(F.content_type.in_({
    ContentType.PHOTO, ContentType.VOICE, ContentType.VIDEO_NOTE,
    ContentType.STICKER, ContentType.VIDEO, ContentType.DOCUMENT,
    ContentType.AUDIO, ContentType.ANIMATION,
}))
async def on_non_text(message: Message, db_user: dict):
    await message.answer(
        "Пока я понимаю только текст.\n"
        "Напиши свои задачи или цель текстовым сообщением."
    )

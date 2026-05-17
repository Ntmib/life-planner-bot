from datetime import date, timedelta

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, ContentType

from bot.db import (
    add_task, get_pending_tasks, get_tasks_for_date,
    update_task_status, postpone_task, get_task,
    advance_task_step, get_next_pending_task, get_user,
)
from bot.services.ai import parse_tasks
from bot.keyboards.inline import task_step_kb, task_next_kb, task_action_kb, continue_kb
from bot.utils import progress_bar, format_task_card

router = Router()


@router.message(F.text & ~F.text.startswith("/"))
async def on_free_text(message: Message, db_user: dict, state):
    """Handle free text input — parse into tasks."""
    current_state = await state.get_state()
    if current_state:
        return

    if not db_user.get("goal"):
        from bot.handlers.onboarding import on_goal_received
        await state.set_state(None)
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
    task_ids = []
    for t in parsed:
        task_id = await add_task(
            user_id=db_user["id"],
            text=t["text"],
            priority=t.get("priority", 2),
            category=t.get("category", "one-time"),
            scheduled_date=today,
            steps=t.get("steps", []),
        )
        task_ids.append(task_id)

    # ONE summary message
    lines = [f"<b>Добавлено {len(parsed)} задач:</b>\n"]
    for i, (t, tid) in enumerate(zip(parsed, task_ids), 1):
        total = len(t.get("steps", []))
        icon = "\U0001f3af" if t.get("priority") == 1 else "\U0001f4cc"
        bar = f"  {progress_bar(0, total)}" if total > 0 else ""
        lines.append(f"{i}. {icon} {t['text']}{bar}")
    lines.append("\nНачни с первой задачи \U0001f447")

    await message.answer("\n".join(lines), parse_mode="HTML")

    # Show first task card with step buttons
    first = await get_task(task_ids[0])
    if first:
        steps = first.get("steps", [])
        if steps:
            await message.answer(
                format_task_card(first),
                reply_markup=task_step_kb(first["id"]),
                parse_mode="HTML",
            )
        else:
            await message.answer(
                format_task_card(first),
                reply_markup=task_action_kb(first["id"]),
                parse_mode="HTML",
            )


# --- Step callbacks ---

@router.callback_query(F.data.startswith("step:done:"))
async def on_step_done(callback: CallbackQuery):
    """Mark one step as done, update progress bar via edit_message."""
    task_id = int(callback.data.split(":")[2])
    task = await advance_task_step(task_id)
    if not task:
        await callback.answer("Задача не найдена.")
        return

    if task["status"] == "done":
        await callback.message.edit_text(
            format_task_card(task),
            reply_markup=task_next_kb(task_id),
            parse_mode="HTML",
        )
        await callback.answer("Задача выполнена!")
    else:
        await callback.message.edit_text(
            format_task_card(task),
            reply_markup=task_step_kb(task_id),
            parse_mode="HTML",
        )
        steps = task.get("steps", [])
        done = task.get("steps_done", 0)
        await callback.answer(f"Шаг {done}/{len(steps)}")


@router.callback_query(F.data.startswith("task:expand:"))
async def on_task_expand(callback: CallbackQuery):
    """Show all steps (expanded view)."""
    task_id = int(callback.data.split(":")[2])
    task = await get_task(task_id)
    if not task:
        await callback.answer("Задача не найдена.")
        return

    await callback.message.edit_text(
        format_task_card(task, expanded=True),
        reply_markup=task_step_kb(task_id),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("task:next:"))
async def on_task_next(callback: CallbackQuery, db_user: dict):
    """Show next pending task after completing one."""
    task = await get_next_pending_task(db_user["id"])
    if not task:
        await callback.message.edit_text(
            "\U0001f389 Все задачи выполнены! Отличная работа.",
            parse_mode="HTML",
        )
        await callback.answer()
        return

    steps = task.get("steps", [])
    kb = task_step_kb(task["id"]) if steps else task_action_kb(task["id"])
    await callback.message.edit_text(
        format_task_card(task),
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "task:continue")
async def on_task_continue(callback: CallbackQuery, db_user: dict):
    """Continue with next pending task (from summary/onboarding)."""
    task = await get_next_pending_task(db_user["id"])
    if not task:
        await callback.answer("Нет задач.", show_alert=True)
        return

    steps = task.get("steps", [])
    kb = task_step_kb(task["id"]) if steps else task_action_kb(task["id"])
    await callback.message.answer(
        format_task_card(task),
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


# --- Task-level callbacks ---

@router.callback_query(F.data.startswith("task:done:"))
async def on_task_done(callback: CallbackQuery):
    task_id = int(callback.data.split(":")[2])
    await update_task_status(task_id, "done")
    task = await get_task(task_id)
    text = task["text"] if task else callback.message.text
    await callback.message.edit_text(
        f"\u2705 <b>{text}</b>\n\nЗадача выполнена!",
        reply_markup=task_next_kb(task_id),
        parse_mode="HTML",
    )
    await callback.answer("Отмечено!")


@router.callback_query(F.data.startswith("task:skip:"))
async def on_task_skip(callback: CallbackQuery, db_user: dict):
    task_id = int(callback.data.split(":")[2])
    await update_task_status(task_id, "skipped")
    task = await get_task(task_id)
    text = task["text"] if task else callback.message.text
    await callback.message.edit_text(
        f"\u23ed <b>{text}</b> - пропущено",
        reply_markup=task_next_kb(task_id),
        parse_mode="HTML",
    )
    await callback.answer("Пропущено.")


@router.callback_query(F.data.startswith("task:postpone:"))
async def on_task_postpone(callback: CallbackQuery):
    task_id = int(callback.data.split(":")[2])
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    await postpone_task(task_id, tomorrow)
    task = await get_task(task_id)
    text = task["text"] if task else callback.message.text
    await callback.message.edit_text(
        f"\U0001f4c5 <b>{text}</b> \u2192 завтра",
        parse_mode="HTML",
    )
    await callback.answer("Перенесено на завтра.")


# --- /tasks command ---

@router.message(F.text == "/tasks")
async def cmd_tasks(message: Message, db_user: dict):
    today = date.today().isoformat()
    tasks = await get_tasks_for_date(db_user["id"], today)

    if not tasks:
        await message.answer("На сегодня задач нет. Напиши что нужно сделать.")
        return

    import json as _json
    lines = [f"<b>Задачи на {today}:</b>\n"]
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

    lines.append(f"\n\u0412\u044b\u043f\u043e\u043b\u043d\u0435\u043d\u043e: {done_count}/{len(tasks)}")
    lines.append(progress_bar(done_count, len(tasks)))

    has_pending = any(t["status"] == "pending" for t in tasks)
    await message.answer(
        "\n".join(lines),
        reply_markup=continue_kb() if has_pending else None,
        parse_mode="HTML",
    )


# --- Non-text handler ---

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

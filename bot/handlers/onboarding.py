from datetime import date

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from bot.db import update_user, add_task, get_next_pending_task
from bot.services.ai import break_down_goal
from bot.keyboards.inline import onboarding_confirm_kb, continue_kb
from bot.utils import progress_bar

router = Router()


class Onboarding(StatesGroup):
    waiting_goal = State()
    confirming_tasks = State()


@router.callback_query(F.data == "onboard:confirm")
async def on_confirm_tasks(callback: CallbackQuery, db_user: dict, state: FSMContext):
    data = await state.get_data()
    tasks = data.get("parsed_tasks", [])
    goal = data.get("goal_text", "")
    today = date.today().isoformat()

    await update_user(db_user["telegram_id"], goal=goal)

    for t in tasks:
        await add_task(
            user_id=db_user["id"],
            text=t["text"],
            priority=t.get("priority", 2),
            category=t.get("category", "goal"),
            scheduled_date=today,
            steps=t.get("steps", []),
        )

    await state.clear()

    # Compact summary with progress bars
    lines = [f"\U0001f3af <b>Цель:</b> {goal}\n"]
    for i, t in enumerate(tasks, 1):
        total = len(t.get("steps", []))
        icon = "\U0001f3af" if t.get("priority") == 1 else "\U0001f4cc"
        bar = f"  {progress_bar(0, total)}" if total > 0 else ""
        lines.append(f"{i}. {icon} {t['text']}{bar}")
    lines.append(f"\n\u2705 {len(tasks)} задач на сегодня. Начни с первой!")

    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=continue_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "onboard:edit")
async def on_edit_goal(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer("Хорошо, напиши цель заново:")
    await state.set_state(Onboarding.waiting_goal)
    await callback.answer()


async def start_onboarding(message: Message, state: FSMContext):
    """Called when an approved user has no goal set."""
    await message.answer(
        "Давай определим твою главную цель.\n\n"
        "Что для тебя сейчас самое важное? Например:\n"
        "\u2022 Запустить YouTube-канал\n"
        "\u2022 Выучить английский\n"
        "\u2022 Наладить режим дня\n\n"
        "Напиши одним сообщением:"
    )
    await state.set_state(Onboarding.waiting_goal)


@router.message(Onboarding.confirming_tasks)
async def on_text_while_confirming(message: Message, db_user: dict, state: FSMContext):
    """User wrote text instead of pressing confirm/edit button."""
    await message.answer(
        "Нажми кнопку выше: <b>Всё верно</b> или <b>Изменить</b>.\n"
        "Или напиши /start чтобы начать заново.",
        parse_mode="HTML",
    )


@router.message(Onboarding.waiting_goal)
async def on_goal_received(message: Message, db_user: dict, state: FSMContext):
    goal = message.text
    if not goal:
        await message.answer("Напиши цель текстом.")
        return

    await message.answer("Анализирую цель и составляю план...")

    try:
        tasks = await break_down_goal(goal)
    except Exception as e:
        await message.answer(f"Ошибка AI: {e}\nПопробуй переформулировать цель.")
        return

    # Compact plan - one message
    lines = [f"\U0001f3af <b>Цель:</b> {goal}\n"]
    for i, t in enumerate(tasks, 1):
        total = len(t.get("steps", []))
        icon = "\U0001f3af" if t.get("priority") == 1 else "\U0001f4cc"
        bar = f"  {progress_bar(0, total)}" if total > 0 else ""
        lines.append(f"{i}. {icon} {t['text']}{bar}")

    await state.update_data(parsed_tasks=tasks, goal_text=goal)
    await state.set_state(Onboarding.confirming_tasks)

    await message.answer(
        "\n".join(lines) + "\n\nВсё верно?",
        reply_markup=onboarding_confirm_kb(),
        parse_mode="HTML",
    )

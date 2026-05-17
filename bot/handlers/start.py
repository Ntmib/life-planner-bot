from aiogram import Router, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext

from bot.config import ADMIN_ID, MAX_AUTO_APPROVE
from bot.db import update_user, count_approved_users

router = Router()

WELCOME_TEXT = (
    "Привет, {name}! Я твой персональный AI-планировщик.\n\n"
    "<b>Как я работаю:</b>\n\n"
    "1. Напиши свою главную цель — я разобью её на задачи\n"
    "2. Каждое утро в 8:00 пришлю план на день (TOP-3 задачи)\n"
    "3. Отмечай выполненное кнопками\n"
    "4. Вечером в 21:00 — итог дня и серия продуктивных дней\n\n"
    "Просто добавляй задачи текстом — я определю приоритеты.\n"
    "Самые важные (те, что ведут к цели) всегда будут наверху.\n\n"
    "<b>Начнём?</b> Напиши свою главную цель.\n"
    "Например: <i>Запустить YouTube-канал</i>"
)

HELP_TEXT = (
    "<b>Как пользоваться ботом</b>\n\n"
    "<b>Шаг 1.</b> Напиши свою цель\n"
    "Просто отправь текстом. Например: <i>Выучить английский</i>\n"
    "Бот разобьёт цель на задачи и спросит подтверждение.\n\n"
    "<b>Шаг 2.</b> Добавляй задачи\n"
    "Пиши что нужно сделать — хоть одну, хоть пять за раз.\n"
    "Бот сам определит, что важнее.\n"
    "Пример: <i>записать видео, купить продукты, позвонить клиенту</i>\n\n"
    "<b>Шаг 3.</b> Отмечай выполненное\n"
    "Под каждой задачей три кнопки:\n"
    "• <b>Сделал</b> — задача выполнена\n"
    "• <b>Пропустить</b> — не буду делать\n"
    "• <b>Перенести</b> — сделаю завтра\n\n"
    "<b>Расписание:</b>\n"
    "• 08:00 — утренний план (3 главных задачи)\n"
    "• 21:00 — итог дня\n\n"
    "<b>Команды:</b>\n"
    "/tasks — показать задачи на сегодня\n"
    "/goal — сменить цель\n"
    "/help — эта инструкция\n\n"
    "Если что-то непонятно — просто напиши, я пойму :)"
)


@router.message(F.text == "/start")
async def cmd_start(message: Message, db_user: dict, state: FSMContext):
    await state.clear()
    telegram_id = message.from_user.id
    name = message.from_user.first_name or "друг"

    # Admin
    if telegram_id == ADMIN_ID:
        if db_user["status"] != "approved":
            await update_user(telegram_id, status="approved")
        await message.answer(
            f"Привет, {name}! Ты администратор.\n"
            "/admin — управление пользователями\n"
            "/tasks — задачи на сегодня\n"
            "/help — инструкция\n\n"
            "Или просто напиши задачи — я всё распарсю.",
            parse_mode="HTML",
        )
        return

    status = db_user["status"]

    if status == "blocked":
        return

    # Auto-approve if under limit
    if status != "approved":
        total = await count_approved_users()
        if total < MAX_AUTO_APPROVE:
            await update_user(telegram_id, status="approved")
            await message.answer(
                WELCOME_TEXT.format(name=name),
                parse_mode="HTML",
            )
            return
        else:
            await message.answer(
                "К сожалению, все места заняты. "
                "Бот пока доступен ограниченному числу пользователей."
            )
            return

    # Already approved — welcome back
    if db_user.get("goal"):
        await message.answer(
            f"С возвращением, {name}!\n"
            "/tasks — задачи на сегодня\n"
            "/help — инструкция\n\n"
            "Или просто напиши новые задачи.",
            parse_mode="HTML",
        )
    else:
        await message.answer(
            WELCOME_TEXT.format(name=name),
            parse_mode="HTML",
        )


@router.message(F.text == "/help")
async def cmd_help(message: Message, db_user: dict):
    await message.answer(HELP_TEXT, parse_mode="HTML")


@router.message(F.text == "/goal")
async def cmd_goal(message: Message, db_user: dict, state: FSMContext):
    from bot.handlers.onboarding import Onboarding
    await message.answer(
        "Напиши новую цель — я заменю старую и разобью на задачи.",
    )
    await state.set_state(Onboarding.waiting_goal)

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def request_access_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Запросить доступ", callback_data="request_access")]
    ])


def admin_approve_kb(telegram_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Одобрить", callback_data=f"approve:{telegram_id}"),
            InlineKeyboardButton(text="Отклонить", callback_data=f"reject:{telegram_id}"),
        ]
    ])


def admin_panel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Ожидающие", callback_data="admin:pending")],
        [InlineKeyboardButton(text="Одобренные", callback_data="admin:approved")],
        [InlineKeyboardButton(text="Заблокированные", callback_data="admin:blocked")],
        [InlineKeyboardButton(text="Статистика", callback_data="admin:stats")],
    ])


def admin_user_actions_kb(telegram_id: int, current_status: str) -> InlineKeyboardMarkup:
    buttons = []
    if current_status != "approved":
        buttons.append(InlineKeyboardButton(text="Одобрить", callback_data=f"approve:{telegram_id}"))
    if current_status != "blocked":
        buttons.append(InlineKeyboardButton(text="Заблокировать", callback_data=f"block:{telegram_id}"))
    if current_status == "blocked":
        buttons.append(InlineKeyboardButton(text="Разблокировать", callback_data=f"approve:{telegram_id}"))
    row = [buttons] if buttons else []
    row.append([InlineKeyboardButton(text="< Назад", callback_data="admin:back")])
    return InlineKeyboardMarkup(inline_keyboard=row)


def briefing_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Готов начать", callback_data="briefing:start"),
            InlineKeyboardButton(text="Изменить план", callback_data="briefing:edit"),
        ]
    ])


def task_action_kb(task_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Сделал", callback_data=f"task:done:{task_id}"),
            InlineKeyboardButton(text="Пропустить", callback_data=f"task:skip:{task_id}"),
            InlineKeyboardButton(text="Перенести", callback_data=f"task:postpone:{task_id}"),
        ]
    ])


def task_step_kb(task_id: int) -> InlineKeyboardMarkup:
    """Buttons for step-by-step task view."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="\u2705 Шаг выполнен", callback_data=f"step:done:{task_id}"),
            InlineKeyboardButton(text="\u23ed Пропустить", callback_data=f"task:skip:{task_id}"),
        ],
        [
            InlineKeyboardButton(text="\U0001f4cb Все шаги", callback_data=f"task:expand:{task_id}"),
        ]
    ])


def task_next_kb(task_id: int) -> InlineKeyboardMarkup:
    """Shown when a task is completed."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="\u25b6 Следующая задача", callback_data=f"task:next:{task_id}")]
    ])


def continue_kb() -> InlineKeyboardMarkup:
    """Button to continue with next pending task."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="\u25b6 Начать", callback_data="task:continue")]
    ])


def onboarding_confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Всё верно", callback_data="onboard:confirm"),
            InlineKeyboardButton(text="Изменить", callback_data="onboard:edit"),
        ]
    ])


def show_all_tasks_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Показать все задачи", callback_data="tasks:show_all")]
    ])

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery, TelegramObject
from aiogram.fsm.context import FSMContext

from bot.config import ADMIN_ID, MAX_AUTO_APPROVE
from bot.db import get_user, create_user, update_user, count_approved_users


class AccessMiddleware(BaseMiddleware):
    """Check user access status before handling any update."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user_obj = None
        if isinstance(event, Message):
            user_obj = event.from_user
        elif isinstance(event, CallbackQuery):
            user_obj = event.from_user

        if not user_obj:
            return await handler(event, data)

        telegram_id = user_obj.id

        # Admin always passes
        if telegram_id == ADMIN_ID:
            user = await get_user(telegram_id)
            if not user:
                user = await create_user(telegram_id, user_obj.username, user_obj.first_name)
            data["db_user"] = user
            return await handler(event, data)

        user = await get_user(telegram_id)

        # /start is always allowed (creates user + auto-approves)
        if isinstance(event, Message) and event.text and event.text.startswith("/start"):
            if not user:
                user = await create_user(telegram_id, user_obj.username, user_obj.first_name)
            # Auto-approve on /start if under limit
            if user["status"] not in ("approved", "blocked"):
                total = await count_approved_users()
                if total < MAX_AUTO_APPROVE:
                    await update_user(telegram_id, status="approved")
                    user = await get_user(telegram_id)
            data["db_user"] = user
            return await handler(event, data)

        # If user is in any FSM state, let the handler process it
        fsm: FSMContext = data.get("state")
        if fsm:
            current_state = await fsm.get_state()
            if current_state:
                if not user:
                    user = await create_user(telegram_id, user_obj.username, user_obj.first_name)
                data["db_user"] = user
                return await handler(event, data)

        # No user record — create and auto-approve
        if not user:
            user = await create_user(telegram_id, user_obj.username, user_obj.first_name)
            total = await count_approved_users()
            if total < MAX_AUTO_APPROVE:
                await update_user(telegram_id, status="approved")
                user = await get_user(telegram_id)
            else:
                if isinstance(event, Message):
                    await event.answer("К сожалению, все места заняты. Нажми /start позже.")
                return

        # Check status
        status = user["status"]

        if status == "approved":
            data["db_user"] = user
            return await handler(event, data)

        # Auto-approve pending/new if under limit
        if status in ("new", "pending"):
            total = await count_approved_users()
            if total < MAX_AUTO_APPROVE:
                await update_user(telegram_id, status="approved")
                user = await get_user(telegram_id)
                data["db_user"] = user
                return await handler(event, data)
            else:
                if isinstance(event, Message):
                    await event.answer("Все места заняты. Попробуй позже.")
                return

        if status == "rejected":
            if isinstance(event, Message):
                await event.answer("К сожалению, доступ отклонён.")
            return

        if status == "blocked":
            return

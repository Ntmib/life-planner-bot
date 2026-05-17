from aiogram import Router, F
from aiogram.types import Message, CallbackQuery

from bot.config import ADMIN_ID
from bot.db import update_user, get_user, get_users_by_status, get_user_stats
from bot.keyboards.inline import admin_panel_kb, admin_user_actions_kb, admin_approve_kb

router = Router()


def admin_only(handler):
    """Decorator: only ADMIN_ID can use this handler."""
    async def wrapper(event, **kwargs):
        user_obj = event.from_user if hasattr(event, "from_user") else None
        if not user_obj or user_obj.id != ADMIN_ID:
            if isinstance(event, CallbackQuery):
                await event.answer("Нет доступа.", show_alert=True)
            return
        return await handler(event, **kwargs)
    return wrapper


@router.message(F.text == "/admin")
async def cmd_admin(message: Message, db_user: dict):
    if message.from_user.id != ADMIN_ID:
        return

    stats = await get_user_stats()
    text = (
        f"<b>Админ-панель</b>\n\n"
        f"Всего: {stats['total']}\n"
        f"Одобрено: {stats['approved']}\n"
        f"Ожидают: {stats['pending']}\n"
        f"Заблокировано: {stats['blocked']}"
    )
    await message.answer(text, reply_markup=admin_panel_kb(), parse_mode="HTML")


@router.callback_query(F.data.startswith("admin:"))
async def on_admin_action(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Нет доступа.", show_alert=True)
        return

    action = callback.data.split(":")[1]

    if action == "stats":
        stats = await get_user_stats()
        text = (
            f"<b>Статистика</b>\n\n"
            f"Всего: {stats['total']}\n"
            f"Одобрено: {stats['approved']}\n"
            f"Ожидают: {stats['pending']}\n"
            f"Заблокировано: {stats['blocked']}"
        )
        await callback.message.edit_text(text, reply_markup=admin_panel_kb(), parse_mode="HTML")
        await callback.answer()
        return

    if action == "back":
        stats = await get_user_stats()
        text = (
            f"<b>Админ-панель</b>\n\n"
            f"Всего: {stats['total']}\n"
            f"Одобрено: {stats['approved']}\n"
            f"Ожидают: {stats['pending']}\n"
            f"Заблокировано: {stats['blocked']}"
        )
        await callback.message.edit_text(text, reply_markup=admin_panel_kb(), parse_mode="HTML")
        await callback.answer()
        return

    # pending / approved / blocked
    users = await get_users_by_status(action)
    if not users:
        await callback.answer(f"Нет пользователей со статусом '{action}'", show_alert=True)
        return

    status_labels = {"pending": "Ожидающие", "approved": "Одобренные", "blocked": "Заблокированные"}
    lines = [f"<b>{status_labels.get(action, action)}</b>\n"]
    for u in users[:20]:
        name = u["first_name"] or "—"
        username = f"@{u['username']}" if u["username"] else ""
        lines.append(f"• {name} {username} (ID: <code>{u['telegram_id']}</code>)")
        if u.get("request_reason") and action == "pending":
            lines.append(f"  Причина: {u['request_reason']}")

    text = "\n".join(lines)

    # For pending, show approve/reject buttons per user
    if action == "pending":
        await callback.message.edit_text(text, parse_mode="HTML")
        for u in users[:10]:
            await callback.message.answer(
                f"{u['first_name'] or '—'} (@{u.get('username', '—')})",
                reply_markup=admin_approve_kb(u["telegram_id"]),
            )
    else:
        await callback.message.edit_text(text, reply_markup=admin_panel_kb(), parse_mode="HTML")

    await callback.answer()


@router.callback_query(F.data.startswith("approve:"))
async def on_approve(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Нет доступа.", show_alert=True)
        return

    target_id = int(callback.data.split(":")[1])
    user = await get_user(target_id)
    if not user:
        await callback.answer("Пользователь не найден.", show_alert=True)
        return

    await update_user(target_id, status="approved", approved_at="datetime('now')")
    await callback.message.edit_text(
        f"✅ {user['first_name'] or '—'} (@{user.get('username', '—')}) — доступ одобрен.",
        parse_mode="HTML",
    )
    await callback.answer("Одобрено!")

    # Notify user
    try:
        await callback.bot.send_message(
            target_id,
            "Доступ одобрён! Давай начнём — расскажи о своей главной цели.\n\n"
            "Что для тебя сейчас самое важное? Например:\n"
            "• Запустить YouTube-канал\n"
            "• Выучить английский\n"
            "• Наладить режим дня",
        )
    except Exception:
        pass


@router.callback_query(F.data.startswith("reject:"))
async def on_reject(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Нет доступа.", show_alert=True)
        return

    target_id = int(callback.data.split(":")[1])
    user = await get_user(target_id)
    if not user:
        await callback.answer("Пользователь не найден.", show_alert=True)
        return

    await update_user(target_id, status="rejected")
    await callback.message.edit_text(
        f"❌ {user['first_name'] or '—'} (@{user.get('username', '—')}) — отклонён.",
        parse_mode="HTML",
    )
    await callback.answer("Отклонено.")

    try:
        await callback.bot.send_message(target_id, "К сожалению, доступ отклонён.")
    except Exception:
        pass


@router.callback_query(F.data.startswith("block:"))
async def on_block(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Нет доступа.", show_alert=True)
        return

    target_id = int(callback.data.split(":")[1])
    user = await get_user(target_id)
    if not user:
        await callback.answer("Пользователь не найден.", show_alert=True)
        return

    await update_user(target_id, status="blocked")
    await callback.message.edit_text(
        f"🚫 {user['first_name'] or '—'} (@{user.get('username', '—')}) — заблокирован.",
        parse_mode="HTML",
    )
    await callback.answer("Заблокировано.")

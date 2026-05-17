import logging
from datetime import date, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot

from bot.config import MORNING_HOUR, MORNING_MINUTE, EVENING_HOUR, EVENING_MINUTE, TOP_TASKS_COUNT
from bot.db import (
    get_all_approved_users, get_tasks_for_date, get_streak,
    get_or_create_daily_log, update_daily_log, get_pending_tasks,
)
from bot.services.ai import generate_briefing_message, generate_evening_summary
from bot.keyboards.inline import briefing_kb, task_action_kb, show_all_tasks_kb

log = logging.getLogger(__name__)

scheduler = AsyncIOScheduler(timezone="Europe/Moscow")


def setup_scheduler(bot: Bot):
    scheduler.add_job(
        morning_briefing,
        "cron",
        hour=MORNING_HOUR,
        minute=MORNING_MINUTE,
        args=[bot],
        id="morning_briefing",
        replace_existing=True,
    )
    scheduler.add_job(
        evening_summary,
        "cron",
        hour=EVENING_HOUR,
        minute=EVENING_MINUTE,
        args=[bot],
        id="evening_summary",
        replace_existing=True,
    )
    scheduler.start()
    log.info("Scheduler started: morning=%02d:%02d, evening=%02d:%02d",
             MORNING_HOUR, MORNING_MINUTE, EVENING_HOUR, EVENING_MINUTE)


async def morning_briefing(bot: Bot):
    """Send morning briefing to all approved users."""
    users = await get_all_approved_users()
    today = date.today().isoformat()
    log.info("Morning briefing for %d users", len(users))

    for user in users:
        try:
            tasks = await get_tasks_for_date(user["id"], today)
            pending = [t for t in tasks if t["status"] == "pending"]

            if not pending:
                # Check for unscheduled tasks
                all_pending = await get_pending_tasks(user["id"])
                if all_pending:
                    pending = all_pending[:TOP_TASKS_COUNT]

            if not pending:
                continue  # No tasks, skip briefing

            streak = await get_streak(user["id"])
            name = user["first_name"] or "друг"

            top = pending[:TOP_TASKS_COUNT]
            rest_count = len(pending) - TOP_TASKS_COUNT

            msg = await generate_briefing_message(top, name, streak)

            if rest_count > 0:
                msg += f"\n\n+ ещё {rest_count} задач"

            await bot.send_message(
                user["telegram_id"],
                msg,
                reply_markup=briefing_kb(),
                parse_mode="HTML",
            )

            # Send action buttons for top tasks
            for t in top:
                await bot.send_message(
                    user["telegram_id"],
                    t["text"],
                    reply_markup=task_action_kb(t["id"]),
                )

        except Exception as e:
            log.error("Briefing error for user %s: %s", user["telegram_id"], e)


async def evening_summary(bot: Bot):
    """Send evening summary to all approved users."""
    users = await get_all_approved_users()
    today = date.today().isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    log.info("Evening summary for %d users", len(users))

    for user in users:
        try:
            tasks = await get_tasks_for_date(user["id"], today)
            if not tasks:
                continue

            done_count = sum(1 for t in tasks if t["status"] == "done")
            total = len(tasks)

            # Calculate streak
            prev_log = None
            try:
                from bot.db import get_or_create_daily_log
                prev_log_data = await get_or_create_daily_log(user["id"], yesterday)
                prev_streak = prev_log_data.get("streak", 0)
            except Exception:
                prev_streak = 0

            streak = (prev_streak + 1) if done_count > 0 else 0

            # Save daily log
            await get_or_create_daily_log(user["id"], today)
            await update_daily_log(
                user["id"], today,
                tasks_total=total,
                tasks_done=done_count,
                streak=streak,
            )

            name = user["first_name"] or "друг"
            msg = await generate_evening_summary(tasks, name, streak)

            await bot.send_message(
                user["telegram_id"],
                msg,
                parse_mode="HTML",
            )

        except Exception as e:
            log.error("Evening summary error for user %s: %s", user["telegram_id"], e)

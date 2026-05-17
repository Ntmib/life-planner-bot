import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from bot.config import BOT_TOKEN
from bot.db import init_db
from bot.middlewares.access import AccessMiddleware
from bot.handlers import start, admin, onboarding, tasks, briefing
from bot.services.scheduler import setup_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger(__name__)


async def main():
    if not BOT_TOKEN:
        log.error("BOT_TOKEN not set! Set LIFE_PLANNER_BOT_TOKEN or BOT_TOKEN env variable.")
        return

    # Init database
    await init_db()
    log.info("Database initialized.")

    # Create bot
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    # Create dispatcher
    dp = Dispatcher()

    # Register middleware
    dp.message.middleware(AccessMiddleware())
    dp.callback_query.middleware(AccessMiddleware())

    # Register routers (order matters: FSM states first)
    dp.include_router(onboarding.router)
    dp.include_router(start.router)
    dp.include_router(admin.router)
    dp.include_router(briefing.router)
    dp.include_router(tasks.router)

    # Setup scheduler
    setup_scheduler(bot)

    # Start polling
    log.info("Bot starting...")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())

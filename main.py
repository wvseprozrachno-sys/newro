import asyncio
import logging

from database import init_db
from userbot import start_userbot, stop_userbot
from admin_bot import start_admin_bot

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
log = logging.getLogger("main")


async def main():
    log.info("Initializing database...")
    await init_db()

    log.info("Starting userbot...")
    await start_userbot()

    log.info("Starting admin bot...")
    await start_admin_bot()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("Shutting down...")

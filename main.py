import asyncio
import logging

from database import init_db
from userbot import start_userbot, stop_userbot
from admin_bot import start_admin_bot, bot as admin_bot_instance
from config import ADMIN_ID

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
log = logging.getLogger("main")


async def main():
    log.info("Initializing database...")
    await init_db()

    # Start userbot and admin bot concurrently.
    # Userbot auth may require a code — it will be requested via admin bot.
    log.info("Starting services...")

    async def run_userbot():
        try:
            await start_userbot()
        except Exception as e:
            log.error(f"Userbot failed to start: {e}")
            try:
                await admin_bot_instance.send_message(
                    ADMIN_ID,
                    f"⚠️ Юзербот не запустился: {e}"
                )
            except Exception:
                pass

    # Run both concurrently — admin bot starts immediately,
    # userbot connects in parallel
    await asyncio.gather(
        run_userbot(),
        start_admin_bot(),
    )


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("Shutting down...")

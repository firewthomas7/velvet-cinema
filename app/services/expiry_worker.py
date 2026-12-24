
import asyncio
import logging

from app.database.session import SessionLocal
from app.services.bookings import expire_holds

logger = logging.getLogger(__name__)


async def expiry_worker():
    while True:
        db = SessionLocal()

        try:
            expired_ids = expire_holds(db)

            if expired_ids:
                logger.info(
                    "Expired %s bookings: %s",
                    len(expired_ids),
                    expired_ids,
                )

        except Exception:
            logger.exception("Booking expiry worker failed")

        finally:
            db.close()

        await asyncio.sleep(60)

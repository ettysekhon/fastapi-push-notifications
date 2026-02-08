import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlmodel import Session

from app.api.routes import health, push_register, push_send, push_unregister
from app.core.config import settings
from app.core.database import create_db_and_tables, engine
from app.services.notification_service import poll_receipts

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def receipt_polling_loop():
    """Background task that periodically polls for push notification receipts."""
    while True:
        await asyncio.sleep(settings.receipt_poll_interval)
        try:
            with Session(engine) as session:
                processed = await poll_receipts(session)
                if processed:
                    logger.info("Processed %d receipts", processed)
        except Exception:
            logger.exception("Receipt polling failed")


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    task = asyncio.create_task(receipt_polling_loop())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title=settings.project_name,
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health.router, prefix=settings.api_prefix)
app.include_router(push_register.router, prefix=settings.api_prefix)
app.include_router(push_unregister.router, prefix=settings.api_prefix)
app.include_router(push_send.router, prefix=settings.api_prefix)

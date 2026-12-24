
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import APP_NAME
from app.database.session import create_tables
import app.models

from app.api.admin_seats import router as admin_seats_router
from app.api.admin_movies import router as admin_movies_router
from app.api.customer_bookings import router as customer_bookings_router
from app.services.expiry_worker import expiry_worker
from app.api.admin_staff import router as admin_staff_router
from app.api.payments import router as payments_router
from app.api.admin_reports import router as admin_reports_router
from app.api.admin_settings import router as admin_settings_router
from app.api.admin_tickets import router as admin_tickets_router
from app.api.customer_tickets import router as customer_tickets_router

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database tables before starting background tasks.
    create_tables()

    task = asyncio.create_task(expiry_worker())

    yield

    task.cancel()

    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(title=APP_NAME, lifespan=lifespan)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def mini_app():
    return FileResponse(STATIC_DIR / "index.html")


app.include_router(admin_seats_router)
app.include_router(admin_movies_router)
app.include_router(customer_bookings_router)
app.include_router(payments_router)
app.include_router(admin_staff_router)
app.include_router(admin_reports_router)
app.include_router(admin_settings_router)
app.include_router(admin_tickets_router)
app.include_router(customer_tickets_router)


@app.get("/health")
def health():
    return {"status": "healthy", "app": APP_NAME}

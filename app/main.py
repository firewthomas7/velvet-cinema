import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect

from app.core.config import APP_NAME
from app.database.session import engine, create_tables
import app.models

from app.api.admin_seats import router as admin_seats_router
from app.api.admin_dashboard import router as admin_dashboard_router
from app.api.admin_audit import router as admin_audit_router
from app.api.admin_movies import router as admin_movies_router
from app.api.customer_bookings import router as customer_bookings_router
from app.api.admin_staff import router as admin_staff_router
from app.api.payments import router as payments_router
from app.api.admin_reports import router as admin_reports_router
from app.api.admin_settings import router as admin_settings_router
from app.api.admin_tickets import router as admin_tickets_router
from app.api.customer_tickets import router as customer_tickets_router

from app.services.expiry_worker import expiry_worker


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize all registered database tables before starting workers.
    print("Initializing database tables...")

    create_tables()

    print("Database table initialization completed.")

    # Start the booking expiry worker.
    task = asyncio.create_task(expiry_worker())

    yield

    # Stop the worker during application shutdown.
    task.cancel()

    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title=APP_NAME,
    lifespan=lifespan,
)


# Static files and Mini App
app.mount(
    "/static",
    StaticFiles(directory=STATIC_DIR),
    name="static",
)


@app.get("/", include_in_schema=False)
def mini_app():
    return FileResponse(STATIC_DIR / "index.html")


# Customer and administration APIs
app.include_router(admin_dashboard_router)
app.include_router(admin_audit_router)
app.include_router(admin_seats_router)
app.include_router(admin_movies_router)
app.include_router(customer_bookings_router)
app.include_router(payments_router)
app.include_router(admin_staff_router)
app.include_router(admin_reports_router)
app.include_router(admin_settings_router)
app.include_router(admin_tickets_router)
app.include_router(customer_tickets_router)


# Application and database health check
@app.get("/health")
def health():
    try:
        database_inspector = inspect(engine)
        bookings_table_exists = database_inspector.has_table("bookings")

        if not bookings_table_exists:
            return {
                "status": "database_error",
                "app": APP_NAME,
                "database_driver": engine.dialect.name,
                "detail": "Required bookings table is missing",
            }

        return {
            "status": "healthy",
            "app": APP_NAME,
            "database_driver": engine.dialect.name,
            "bookings_table_exists": True,
        }

    except Exception:
        from fastapi.responses import JSONResponse

        return JSONResponse(
            status_code=503,
            content={
                "status": "database_error",
                "app": APP_NAME,
                "detail": "Database health check failed",
            },
        )

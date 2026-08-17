from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from . import models
from .config import settings
from .database import Base, engine
from .routers import ai_assistant, assets, audit, auth, backups, monitoring, notifications, reports, tickets, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Dev/portfolio convenience: create tables if they don't exist yet.
    # A production deployment would replace this with Alembic migrations
    # so schema changes are versioned instead of inferred from the models.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Unified IT helpdesk, infrastructure monitoring, asset management, "
        "backups, log analytics, reporting, and AI-assisted support."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(tickets.router)
app.include_router(assets.router)
app.include_router(monitoring.router)
app.include_router(backups.router)
app.include_router(reports.router)
app.include_router(notifications.router)
app.include_router(audit.router)
app.include_router(ai_assistant.router)

# Exposes GET /metrics in Prometheus exposition format: request counts,
# latency histograms, and in-progress requests, broken down by handler and
# status code. docker/prometheus.yml scrapes this in the full stack.
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)


@app.get("/api/health", tags=["health"])
def health_check():
    return {"status": "ok", "service": settings.APP_NAME, "environment": settings.ENVIRONMENT}

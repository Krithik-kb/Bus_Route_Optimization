from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator
import logging
import sqlite3

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database.connection import (
    DatabaseUnavailable,
    close_database_connection,
)
from app.routers import buses, dashboard, health, imports, routes, scenarios, school, stops, students
from app.services.errors import RecordConflict

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    yield
    close_database_connection()


app = FastAPI(
    title="RouteWise API",
    description="Backend API for PS-09 capacity-constrained school bus route planning.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RecordConflict)
async def handle_record_conflict(_: Request, exc: RecordConflict) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(DatabaseUnavailable)
async def handle_database_unavailable(_: Request, exc: RuntimeError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.exception_handler(sqlite3.Error)
async def handle_database_operation_error(_: Request, exc: sqlite3.Error) -> JSONResponse:
    logger.error("SQLite operation failed (%s).", type(exc).__name__)
    return JSONResponse(
        status_code=503,
        content={"detail": "The local SQLite database operation failed."},
    )


app.include_router(health.router)
app.include_router(buses.router)
app.include_router(students.router)
app.include_router(stops.router)
app.include_router(dashboard.router)
app.include_router(routes.router)
app.include_router(scenarios.router)
app.include_router(school.router)
app.include_router(imports.router)

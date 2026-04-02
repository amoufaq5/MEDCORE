"""MedCore AI — FastAPI application entry point."""

import uuid
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from backend.app.api.routes import auth, health, patient, pharma, query
from backend.app.config import get_settings
from backend.app.data.database import close_mongo, close_redis, engine
from backend.app.data.models.patient import EncryptedString
from backend.app.engine.inference import get_engine

logger = structlog.get_logger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle."""
    # Startup
    logger.info("starting_medcore_ai", env=settings.APP_ENV)

    # Configure PHI encryption key
    if settings.PHI_ENCRYPTION_KEY:
        EncryptedString.set_key(settings.PHI_ENCRYPTION_KEY)

    # Warm up inference engine
    _ = get_engine()
    logger.info("inference_engine_initialized")

    yield

    # Shutdown
    logger.info("shutting_down_medcore_ai")
    inference = get_engine()
    await inference.close()
    await close_mongo()
    await close_redis()
    await engine.dispose()


app = FastAPI(
    title="MedCore AI",
    description="Medical Intelligence Platform API",
    version="0.1.0",
    docs_url="/docs" if settings.APP_ENV != "production" else None,
    redoc_url="/redoc" if settings.APP_ENV != "production" else None,
    lifespan=lifespan,
)

# ── Middleware ──────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    """Inject X-Request-ID header on every response."""
    request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


# ── Exception Handlers ─────────────────────────────────────────────────────


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


@app.exception_handler(ValidationError)
async def validation_exception_handler(request: Request, exc: ValidationError):
    return JSONResponse(status_code=422, content={"error": "Validation error", "details": exc.errors()})


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.error("unhandled_exception", error=str(exc), path=request.url.path)
    return JSONResponse(status_code=500, content={"error": "Internal server error"})


# ── Routes ─────────────────────────────────────────────────────────────────

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(patient.router)
app.include_router(query.router)
app.include_router(pharma.router)

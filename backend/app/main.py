import asyncio
import psutil
import logging
import os
import re

from fastapi.exceptions import RequestValidationError

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend.app.api.chat import router as chat_router
from backend.app.api.documents import router as documents_router
from backend.app.api.metrics import router as metrics_router
from backend.app.api.vault import router as vault_router

from backend.app.database.db import vault

from backend.app.engines.adaptive_engine import (
    get_hardware_resources,
    select_execution_plan
)

from backend.app.api.privacy import router as privacy_router

from backend.app.api.memory import router as memory_router

from backend.app.api.backups import router as backups_router

from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

logger = logging.getLogger(__name__)
request_lock = asyncio.Lock()

async def monitor_vault_timeout():

    while True:

        await asyncio.sleep(1)

        async with request_lock:

            vault.expire_if_idle()


@asynccontextmanager
async def lifespan(app: FastAPI):

    monitor_task = asyncio.create_task(
        monitor_vault_timeout()
    )

    try:

        yield

    finally:

        monitor_task.cancel()

        await asyncio.gather(
            monitor_task,
            return_exceptions=True
        )

        vault.lock()


app = FastAPI(
    title="PrivateMind AI",
    description="Privacy-first offline intelligence system",
    version="0.2.0",
    lifespan=lifespan,
    debug=False
)


app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["127.0.0.1", "localhost"]
)

@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    request: Request,
    exc: RequestValidationError
):

    return JSONResponse(
        status_code=422,
        content={
            "detail": (
                "Invalid request data. "
                "Please check the supplied values "
                "and try again."
            ),
            "error_code": "VALIDATION_ERROR"
        },
        headers={
            "Cache-Control": "no-store"
        }
    )


PUBLIC_ENDPOINTS = {
    "/api/v1/vault/status",
    "/api/v1/vault/unlock",
    "/api/v1/system/health",
    "/api/v1/system/resources",
    "/api/v1/system/hardware",
    "/api/v1/system/adaptive-plan"
}


ALLOWED_ORIGINS = {
    "http://127.0.0.1:5174",
    "http://localhost:5174",
    "http://127.0.0.1:8001",
    "http://localhost:8001"
}


@app.middleware("http")
async def vault_security(request: Request, call_next):

    path = request.url.path

    if not path.startswith("/api/v1/"):

        return await call_next(request)

    origin = request.headers.get("origin")

    if origin and origin not in ALLOWED_ORIGINS:

        return JSONResponse(
            status_code=403,
            content={"detail": "Origin not allowed."},
            headers={"Cache-Control": "no-store"}
        )

    # Public hardware monitoring must not renew sessions.

    if (
        path.startswith("/api/v1/system/")
        and path in PUBLIC_ENDPOINTS
    ):

        return await call_next(request)

    async with request_lock:

        vault.expire_if_idle()

        token = request.headers.get(
            "X-Vault-Token", ""
        )

        protected = path not in PUBLIC_ENDPOINTS

        if protected:

            if not vault.unlocked:

                return JSONResponse(
                    status_code=423,
                    content={
                        "detail": (
                            "Secure Vault is locked "
                            "or the session has expired."
                        )
                    },
                    headers={"Cache-Control": "no-store"}
                )

            if not vault.authorize(token):

                return JSONResponse(
                    status_code=401,
                    content={
                        "detail": "Invalid vault session."
                    },
                    headers={"Cache-Control": "no-store"}
                )

        renew_activity = (
            protected
            and request.method in {
                "POST",
                "PUT",
                "PATCH",
                "DELETE"
            }
        )

        try:

            response = await call_next(request)

            response.headers["Cache-Control"] = "no-store"

            return response

        finally:

            if renew_activity:

                vault.touch(token)

@app.middleware("http")
async def api_response_protection(
    request: Request,
    call_next
):

    path = request.url.path

    if not path.startswith("/api/v1/"):

        return await call_next(request)

    try:

        response = await call_next(request)

    except Exception as exc:

        logger.error(
            "Unexpected API failure: %s",
            type(exc).__name__
        )

        response = JSONResponse(
            status_code=500,
            content={
                "detail": (
                    "An unexpected internal error occurred. "
                    "Please try again."
                ),
                "error_code": "INTERNAL_ERROR"
            }
        )

    response.headers["Cache-Control"] = "no-store"

    response.headers["X-Content-Type-Options"] = (
        "nosniff"
    )

    return response

app.include_router(chat_router)
app.include_router(documents_router)
app.include_router(metrics_router)
app.include_router(vault_router)
app.include_router(privacy_router)
app.include_router(memory_router)
app.include_router(backups_router)


@app.get("/")
def root():

    return {
        "application": "PrivateMind AI",
        "version": "0.2.0",
        "status": "running"
    }


@app.get("/api/v1/system/health")
def health():

    return {
        "status": "healthy",
        "backend": "FastAPI",
        "vault_unlocked": vault.unlocked
    }


@app.get("/api/v1/system/resources")
def system_resources():

    ram = psutil.virtual_memory()

    return {
        "cpu_percent": psutil.cpu_percent(interval=0.1),
        "ram_total_gb": round(ram.total / 1024**3, 2),
        "ram_available_gb": round(ram.available / 1024**3, 2),
        "ram_usage_percent": ram.percent
    }


@app.get("/api/v1/system/hardware")
def hardware():

    return get_hardware_resources()


@app.get("/api/v1/system/adaptive-plan")
def adaptive_plan():

    return select_execution_plan("auto")

FRONTEND_DIRECTORY = (
    Path(__file__).resolve().parents[2]
    / "desktop"
    / "dist"
)


def workspace_frame_policy():
    # Only explicitly approved, dedicated Vercel origins may embed the UI.
    # Never grant that origin API CORS access.
    origin = os.getenv("PRIVATEMIND_WEB_ORIGIN", "").strip()
    if re.fullmatch(r"https://[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.vercel\.app", origin):
        return "frame-ancestors " + origin
    return "frame-ancestors 'none'"


@app.get("/workspace", include_in_schema=False)
def workspace():

    index_path = (
        FRONTEND_DIRECTORY / "index.html"
    )

    if not index_path.is_file():

        return JSONResponse(
            status_code=503,
            content={
                "detail": "Build the frontend first."
            }
        )

    return FileResponse(
        index_path,
        headers={
            "Cache-Control": "no-store",
            "Content-Security-Policy": workspace_frame_policy(),
            "Referrer-Policy": "no-referrer"
        }
    )


assets_directory = FRONTEND_DIRECTORY / "assets"

if assets_directory.is_dir():

    app.mount(
        "/assets",
        StaticFiles(
            directory=assets_directory
        ),
        name="frontend-assets"
    )
import logging
import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout

from . import frontend, models
from .database import create_tables_when_ready, database_name, engine
from .middleware import LimitRequestSize, SecurityHeaders
from .routers import auth_router, leaderboard, practice, puzzles, stats

create_tables_when_ready(models.Base.metadata)

app = FastAPI(title="SudoRank API", version="1.0.0-rc.1")

# Which web pages may call this API. Defaults to Vite's dev server; set
# SUDORANK_ALLOWED_ORIGINS (comma-separated) when the frontend is hosted.
ALLOWED_ORIGINS = os.environ.get(
    "SUDORANK_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",")

# Added before CORS so that their replies (e.g. 'too large') still carry the CORS headers.
app.add_middleware(LimitRequestSize)
FRONTEND_DIR = frontend.find_directory()
app.add_middleware(
    SecurityHeaders,
    content_security_policy=frontend.content_security_policy(FRONTEND_DIR) if FRONTEND_DIR else None,
    hsts=os.environ.get("SUDORANK_HSTS") == "1",  # set when hosted behind HTTPS
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError):
    """
    Say what was wrong without repeating what was sent. The default reply echoes
    the input, which sends passwords back and crashes on malformed text.
    """
    detail = [{"type": item["type"], "loc": item["loc"], "msg": item["msg"]} for item in error.errors()]
    return JSONResponse(status_code=422, content={"detail": detail})


@app.exception_handler(OperationalError)
@app.exception_handler(PoolTimeout)
async def database_unavailable(request: Request, error: Exception):
    """The database is down, restarting or overloaded: say so, and let the page retry later."""
    logging.getLogger("uvicorn.error").error("Database problem: %s", type(error).__name__)
    return JSONResponse(
        status_code=503,
        content={"detail": "SudoRank can't reach its database right now. Please try again in a moment."},
        headers={"Retry-After": "5"},
    )


app.include_router(auth_router.router)
app.include_router(puzzles.router)
app.include_router(leaderboard.router)
app.include_router(practice.router)
app.include_router(stats.router)


@app.get("/api/health")
def health_check():
    """Used by hosting services to see whether the app can really do its job."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(status_code=503, content={"status": "unavailable", "database": database_name()})
    return {"status": "ok", "database": database_name()}


# Last, so the API addresses above win. Without a built page (frontend/dist) it is API-only.
if FRONTEND_DIR:
    frontend.mount(app, FRONTEND_DIR)

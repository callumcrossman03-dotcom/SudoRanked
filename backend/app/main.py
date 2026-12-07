import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import models
from .database import engine
from .routers import auth_router, leaderboard, practice, puzzles, stats

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="SudoRank API", version="0.5.0")

# Which web pages may call this API. Defaults to Vite's dev server; set
# SUDORANK_ALLOWED_ORIGINS (comma-separated) when the frontend is hosted.
ALLOWED_ORIGINS = os.environ.get(
    "SUDORANK_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(puzzles.router)
app.include_router(leaderboard.router)
app.include_router(practice.router)
app.include_router(stats.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok"}

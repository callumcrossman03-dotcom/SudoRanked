import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


# ---- Auth ----

class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    # bcrypt has a hard 72-byte limit on the input secret.
    password: str = Field(min_length=6, max_length=72)


class UserOut(BaseModel):
    id: int
    username: str
    created_at: datetime.datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---- Puzzle grids ----

GridType = List[int]  # length-81 list, 0 = blank


class DailyPuzzleOut(BaseModel):
    puzzle_date: datetime.date
    difficulty: str
    grid: Optional[GridType] = None  # withheld until the player's clock is running
    attempt_status: str  # "not_started" | "in_progress" | "completed"
    elapsed_seconds: Optional[float] = None
    started_at: Optional[datetime.datetime] = None  # for resuming the client-side timer display


class SubmitGrid(BaseModel):
    grid: GridType
    # Which day's puzzle this answers, so a solve that straddles the UTC reset
    # gets a clear message. Unused by practice mode.
    puzzle_date: Optional[datetime.date] = None


class SubmitResult(BaseModel):
    is_correct: bool
    elapsed_seconds: Optional[float] = None
    message: str


class PracticePuzzleOut(BaseModel):
    id: int
    difficulty: str
    grid: GridType


class PracticeCheckResult(BaseModel):
    is_correct: bool
    incorrect_cells: List[int] = []


# ---- Leaderboards ----

class DailyLeaderboardEntry(BaseModel):
    rank: int
    username: str
    elapsed_seconds: float
    points: int


class AllTimeLeaderboardEntry(BaseModel):
    rank: int
    username: str
    total_points: int
    days_played: int


# ---- Personal stats ----

class SolveRecord(BaseModel):
    puzzle_date: datetime.date
    elapsed_seconds: float
    rank: int
    finishers: int
    points: int


class StatsOut(BaseModel):
    days_played: int
    total_points: int
    best_seconds: Optional[float] = None
    average_seconds: Optional[float] = None
    current_streak: int
    longest_streak: int
    today: Optional[SolveRecord] = None
    history: List[SolveRecord]

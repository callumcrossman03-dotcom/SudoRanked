import datetime
from typing import Annotated, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

# bcrypt only accepts this many bytes. Bytes, not characters: accented letters
# and emoji take more than one each.
MAX_PASSWORD_BYTES = 72


# ---- Auth ----

class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=6)

    @field_validator("password")
    @classmethod
    def fits_bcrypt(cls, password: str) -> str:
        if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
            raise ValueError("Password is too long. Accented letters and emoji count as more than one.")
        return password


class UserOut(BaseModel):
    id: int
    username: str
    created_at: datetime.datetime

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---- Puzzle grids ----

GridType = List[int]  # length-81 list, 0 = blank


class DailyPuzzleOut(BaseModel):
    puzzle_date: datetime.date
    difficulty: str
    grid: Optional[GridType] = None  # withheld until the player's clock is running
    attempt_status: Literal["not_started", "in_progress", "completed"]
    elapsed_seconds: Optional[float] = None
    started_at: Optional[datetime.datetime] = None  # for resuming the client-side timer display


Cell = Annotated[int, Field(ge=0, le=9)]


class SubmitGrid(BaseModel):
    grid: List[Cell] = Field(min_length=81, max_length=81)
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
    empty_cells: int = 0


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

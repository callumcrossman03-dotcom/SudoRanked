import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import auth, models, schemas, services, sudoku
from ..database import get_db

router = APIRouter(prefix="/api/puzzle", tags=["daily puzzle"])


def _todays_puzzle(db: Session) -> models.DailyPuzzle:
    return services.get_or_create_daily_puzzle(db, services.utc_today())


def _puzzle_response(daily: models.DailyPuzzle, attempt) -> schemas.DailyPuzzleOut:
    """Describe today's puzzle as seen by a player with this attempt (or none)."""
    if attempt is None:
        status = "not_started"
    elif attempt.is_correct:
        status = "completed"
    else:
        status = "in_progress"

    return schemas.DailyPuzzleOut(
        puzzle_date=daily.puzzle_date,
        difficulty=daily.difficulty,
        # Sending the grid before /start would let someone solve it off the
        # clock by reading the network response.
        grid=json.loads(daily.puzzle_json) if attempt else None,
        attempt_status=status,
        elapsed_seconds=attempt.elapsed_seconds if attempt else None,
        started_at=attempt.started_at if attempt else None,
        running_seconds=(models.utcnow() - attempt.started_at).total_seconds() if status == "in_progress" else None,
        # So a finished board shows filled in on any device.
        solution=json.loads(daily.solution_json) if status == "completed" else None,
    )


@router.get("/daily", response_model=schemas.DailyPuzzleOut)
def get_daily_puzzle(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    daily = _todays_puzzle(db)
    return _puzzle_response(daily, services.find_attempt(db, current_user.id, daily.id))


@router.post("/daily/start", response_model=schemas.DailyPuzzleOut)
def start_daily_puzzle(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    daily = _todays_puzzle(db)
    # The server stamps the start time. Calling /start again returns the same
    # attempt, so refreshing the page can't reset the clock.
    attempt = services.get_or_create(
        db,
        lambda: services.find_attempt(db, current_user.id, daily.id),
        lambda: models.DailyAttempt(
            user_id=current_user.id,
            daily_puzzle_id=daily.id,
            started_at=models.utcnow(),
        ),
    )
    if attempt.is_correct:
        raise HTTPException(status_code=400, detail="You already completed today's puzzle")
    return _puzzle_response(daily, attempt)


@router.post("/daily/submit", response_model=schemas.SubmitResult)
def submit_daily_puzzle(
    payload: schemas.SubmitGrid,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    daily = _todays_puzzle(db)

    if payload.puzzle_date and payload.puzzle_date != daily.puzzle_date:
        raise HTTPException(
            status_code=400,
            detail="That puzzle's day has ended. Refresh the page to play today's puzzle.",
        )

    attempt = services.find_attempt(db, current_user.id, daily.id)
    if attempt is None or attempt.started_at is None:
        raise HTTPException(status_code=400, detail="You must start today's puzzle before submitting")
    if attempt.is_correct:
        return schemas.SubmitResult(
            is_correct=True,
            elapsed_seconds=attempt.elapsed_seconds,
            message="Already completed today's puzzle.",
        )

    empty = payload.grid.count(0)
    if empty:
        # An unfinished board is not an attempt: it neither counts nor says anything about the answer.
        return schemas.SubmitResult(
            is_correct=False,
            message=f"The board isn't full yet: {empty} {'square is' if empty == 1 else 'squares are'} still empty.",
        )

    is_correct = sudoku.matches_solution(payload.grid, json.loads(daily.solution_json))
    attempt.attempt_count = (attempt.attempt_count or 0) + 1
    if is_correct:
        # Server stamps submit time; elapsed is computed server-side only.
        attempt.submitted_at = models.utcnow()
        attempt.elapsed_seconds = (attempt.submitted_at - attempt.started_at).total_seconds()
        attempt.is_correct = True
    db.commit()

    return schemas.SubmitResult(
        is_correct=is_correct,
        elapsed_seconds=attempt.elapsed_seconds if is_correct else None,
        message="Correct! Time recorded." if is_correct else "Not quite: at least one number is wrong. Keep trying.",
    )

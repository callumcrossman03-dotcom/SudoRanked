import json
import time

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.orm import Session

from .. import auth, models, ratelimit, schemas, services, sudoku
from ..database import get_db

# Practice is for logged-in players (Sprint 1, requirement 7).
router = APIRouter(
    prefix="/api/practice",
    tags=["practice"],
    dependencies=[Depends(auth.get_current_user)],
)


@router.post("/new", response_model=schemas.PracticePuzzleOut)
def new_practice_puzzle(
    difficulty: str = "medium",
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    # Each puzzle costs the server real work and a saved row, so one player can't ask for endless numbers.
    waiting = ratelimit.PRACTICE_CREATE.wait_time(current_user.id)
    if waiting:
        raise ratelimit.refuse(waiting, "new puzzles")
    ratelimit.PRACTICE_CREATE.record(current_user.id)
    if difficulty not in sudoku.DIFFICULTY_CLUES:
        difficulty = "medium"

    services.delete_old_practice_puzzles(db, time.monotonic())
    puzzle, solution = sudoku.generate_puzzle(difficulty)
    row = models.PracticePuzzle(
        puzzle_json=json.dumps(puzzle),
        solution_json=json.dumps(solution),
        difficulty=difficulty,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    return schemas.PracticePuzzleOut(id=row.id, difficulty=row.difficulty, grid=puzzle)


@router.post("/{practice_id}/check", response_model=schemas.PracticeCheckResult)
def check_practice_puzzle(
    payload: schemas.SubmitGrid,
    practice_id: int = Path(ge=1, le=2**63 - 1),  # the largest number SQLite can hold
    db: Session = Depends(get_db),
):
    row = db.query(models.PracticePuzzle).filter(models.PracticePuzzle.id == practice_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Practice puzzle not found")

    solution = json.loads(row.solution_json)
    # A blank cell is unfinished, not wrong, so it isn't flagged.
    incorrect = [i for i, (entered, answer) in enumerate(zip(payload.grid, solution)) if entered and entered != answer]
    empty = payload.grid.count(0)

    return schemas.PracticeCheckResult(
        is_correct=not incorrect and not empty,
        incorrect_cells=incorrect,
        empty_cells=empty,
    )

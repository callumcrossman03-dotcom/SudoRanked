import datetime
import json
from collections import defaultdict
from typing import NamedTuple

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from . import models, sudoku


def utc_today() -> datetime.date:
    """The current puzzle day. Resets at UTC midnight for every player."""
    return datetime.datetime.now(datetime.timezone.utc).date()


def get_or_create(db: Session, find, build):
    """
    Return find(), inserting build() first if there is nothing to find.

    Safe when two requests race: the database's unique constraint rejects the
    second insert, and that request reads the first one's row instead.
    """
    row = find()
    if row:
        return row
    row = build()
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return find()
    db.refresh(row)
    return row


def get_or_create_daily_puzzle(db: Session, for_date: datetime.date) -> models.DailyPuzzle:
    """
    Lazy generation: the first request for a date generates and stores its
    puzzle, and everyone after that gets the same one.
    """

    def find():
        return db.query(models.DailyPuzzle).filter(models.DailyPuzzle.puzzle_date == for_date).first()

    def build():
        puzzle, solution = sudoku.generate_puzzle("medium")
        return models.DailyPuzzle(
            puzzle_date=for_date,
            puzzle_json=json.dumps(puzzle),
            solution_json=json.dumps(solution),
            difficulty="medium",
        )

    return get_or_create(db, find, build)


PRACTICE_KEEP_DAYS = 30
_last_practice_cleanup = 0.0


def delete_old_practice_puzzles(db: Session, now: float, days: int = PRACTICE_KEEP_DAYS, every: float = 3600) -> int:
    """
    Practice puzzles are throwaway, but each one is a saved row. Remove the ones older than
    `days`, at most once an `every` seconds. Returns how many were removed (0 when it skipped).
    """
    global _last_practice_cleanup
    if now - _last_practice_cleanup < every:
        return 0
    _last_practice_cleanup = now
    cutoff = models.utcnow() - datetime.timedelta(days=days)
    removed = db.query(models.PracticePuzzle).filter(models.PracticePuzzle.created_at < cutoff).delete()
    db.commit()
    return removed


def find_attempt(db: Session, user_id: int, daily_puzzle_id: int):
    return (
        db.query(models.DailyAttempt)
        .filter(
            models.DailyAttempt.user_id == user_id,
            models.DailyAttempt.daily_puzzle_id == daily_puzzle_id,
        )
        .first()
    )


# Simple, transparent scoring curve for the MVP: 1st place gets 100 points,
# decreasing by 10 per rank down to a floor of 10 points for finishing.
# This can be revisited/tuned in a later sprint.
def points_for_rank(rank: int) -> int:
    return max(10, 100 - (rank - 1) * 10)


class RankedAttempt(NamedTuple):
    rank: int
    attempt: models.DailyAttempt
    points: int


def _is_solved():
    return (
        models.DailyAttempt.is_correct.is_(True),
        models.DailyAttempt.elapsed_seconds.isnot(None),
    )


def ranked_boards(db: Session, daily_puzzle_ids=None):
    """
    Solved attempts grouped by puzzle, fastest first:
    {daily_puzzle_id: [RankedAttempt, ...]}.

    Every leaderboard and stats figure comes from here, so they can't disagree.
    It is a single query no matter how many days are involved.
    """
    query = (
        db.query(models.DailyAttempt)
        .options(joinedload(models.DailyAttempt.user), joinedload(models.DailyAttempt.daily_puzzle))
        .filter(*_is_solved())
        .order_by(models.DailyAttempt.elapsed_seconds.asc())
    )
    if daily_puzzle_ids is not None:
        query = query.filter(models.DailyAttempt.daily_puzzle_id.in_(daily_puzzle_ids))

    boards = defaultdict(list)
    for attempt in query:
        board = boards[attempt.daily_puzzle_id]
        rank = len(board) + 1
        board.append(RankedAttempt(rank, attempt, points_for_rank(rank)))
    return boards


def daily_standings(db: Session, for_date: datetime.date) -> list:
    puzzle = db.query(models.DailyPuzzle).filter(models.DailyPuzzle.puzzle_date == for_date).first()
    if not puzzle:
        return []
    return [
        {
            "rank": rank,
            "username": attempt.user.username,
            "elapsed_seconds": round(attempt.elapsed_seconds, 2),
            "points": points,
        }
        for rank, attempt, points in ranked_boards(db, [puzzle.id])[puzzle.id]
    ]


def alltime_standings(db: Session) -> list:
    """
    Total points across every day. Recomputed on request rather than stored,
    so totals can't drift out of sync with the underlying attempts.
    """
    totals = defaultdict(int)
    days_played = defaultdict(int)
    for board in ranked_boards(db).values():
        for _, attempt, points in board:
            totals[attempt.user.username] += points
            days_played[attempt.user.username] += 1

    # Equal points share a rank (1, 1, 3), listed alphabetically.
    ordered = sorted(totals, key=lambda name: (-totals[name], name))
    standings = []
    for position, name in enumerate(ordered, start=1):
        tied = standings and standings[-1]["total_points"] == totals[name]
        standings.append(
            {
                "rank": standings[-1]["rank"] if tied else position,
                "username": name,
                "total_points": totals[name],
                "days_played": days_played[name],
            }
        )
    return standings


def streaks(solved_dates, today: datetime.date):
    """
    Return (current, longest) runs of consecutive solved days. The current
    streak stays alive through today if yesterday was solved, since today's
    puzzle can still be finished.
    """
    longest = run = 0
    previous = None
    for day in sorted(set(solved_dates)):
        consecutive = previous is not None and day - previous == datetime.timedelta(days=1)
        run = run + 1 if consecutive else 1
        longest = max(longest, run)
        previous = day
    alive = previous is not None and (today - previous).days <= 1
    return (run if alive else 0), longest


def user_stats(db: Session, user_id: int, today: datetime.date) -> dict:
    """One player's solve history and totals."""
    solved_puzzle_ids = db.query(models.DailyAttempt.daily_puzzle_id).filter(
        models.DailyAttempt.user_id == user_id, *_is_solved()
    )
    history = []
    for board in ranked_boards(db, solved_puzzle_ids).values():
        mine = next(entry for entry in board if entry.attempt.user_id == user_id)
        history.append(
            {
                "puzzle_date": mine.attempt.daily_puzzle.puzzle_date,
                "elapsed_seconds": round(mine.attempt.elapsed_seconds, 2),
                "rank": mine.rank,
                "finishers": len(board),
                "points": mine.points,
            }
        )
    history.sort(key=lambda entry: entry["puzzle_date"], reverse=True)

    times = [entry["elapsed_seconds"] for entry in history]
    current_streak, longest_streak = streaks([entry["puzzle_date"] for entry in history], today)
    return {
        "days_played": len(history),
        "total_points": sum(entry["points"] for entry in history),
        "best_seconds": min(times) if times else None,
        "average_seconds": round(sum(times) / len(times), 2) if times else None,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "today": next((entry for entry in history if entry["puzzle_date"] == today), None),
        "history": history,
    }

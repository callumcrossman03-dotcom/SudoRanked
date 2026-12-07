import datetime
import json

from sqlalchemy.orm import Session

from . import models, sudoku


def utc_today() -> datetime.date:
    """The current puzzle day. Resets at UTC midnight for every player."""
    return datetime.datetime.now(datetime.timezone.utc).date()


def get_or_create_daily_puzzle(db: Session, for_date: datetime.date) -> models.DailyPuzzle:
    """
    Lazy generation: look up today's puzzle; if it doesn't exist yet
    (i.e. nobody has requested it today), generate one and store it so every
    subsequent player that day gets the exact same puzzle.
    """
    existing = (
        db.query(models.DailyPuzzle)
        .filter(models.DailyPuzzle.puzzle_date == for_date)
        .first()
    )
    if existing:
        return existing

    puzzle, solution = sudoku.generate_puzzle("medium")
    row = models.DailyPuzzle(
        puzzle_date=for_date,
        puzzle_json=json.dumps(puzzle),
        solution_json=json.dumps(solution),
        difficulty="medium",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


# Simple, transparent scoring curve for the MVP: 1st place gets 100 points,
# decreasing by 10 per rank down to a floor of 10 points for finishing.
# This can be revisited/tuned in a later sprint.
def points_for_rank(rank: int) -> int:
    return max(10, 100 - (rank - 1) * 10)


def rank_daily_attempts(db: Session, daily_puzzle_id: int):
    """
    Return correct attempts for a given daily puzzle, ordered by elapsed
    time ascending (fastest first), each annotated with rank + points.
    """
    attempts = (
        db.query(models.DailyAttempt)
        .filter(
            models.DailyAttempt.daily_puzzle_id == daily_puzzle_id,
            models.DailyAttempt.is_correct.is_(True),
            models.DailyAttempt.elapsed_seconds.isnot(None),
        )
        .order_by(models.DailyAttempt.elapsed_seconds.asc())
        .all()
    )
    results = []
    for idx, attempt in enumerate(attempts):
        rank = idx + 1
        results.append((rank, attempt, points_for_rank(rank)))
    return results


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
    """
    One player's solve history and totals. Ranks and points are recomputed
    from attempts (same as the leaderboards) so the two can't disagree.
    """
    solved = (
        db.query(models.DailyAttempt)
        .join(models.DailyPuzzle)
        .filter(
            models.DailyAttempt.user_id == user_id,
            models.DailyAttempt.is_correct.is_(True),
            models.DailyAttempt.elapsed_seconds.isnot(None),
        )
        .order_by(models.DailyPuzzle.puzzle_date.desc())
        .all()
    )

    history = []
    today_result = None
    for attempt in solved:
        ranked = rank_daily_attempts(db, attempt.daily_puzzle_id)
        rank, points = next((r, p) for r, a, p in ranked if a.id == attempt.id)
        puzzle_date = attempt.daily_puzzle.puzzle_date
        history.append(
            {
                "puzzle_date": puzzle_date,
                "elapsed_seconds": round(attempt.elapsed_seconds, 2),
                "rank": rank,
                "finishers": len(ranked),
                "points": points,
            }
        )
        if puzzle_date == today:
            today_result = history[-1]

    times = [entry["elapsed_seconds"] for entry in history]
    current_streak, longest_streak = streaks([e["puzzle_date"] for e in history], today)
    return {
        "days_played": len(history),
        "total_points": sum(entry["points"] for entry in history),
        "best_seconds": min(times) if times else None,
        "average_seconds": round(sum(times) / len(times), 2) if times else None,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "today": today_result,
        "history": history,
    }

"""
Throwaway backend with sample players for the browser tests, on port 8001.
The database comes from SUDORANK_QA_DATABASE_URL (see qa/db_tool.py).
"""
import datetime, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import db_tool  # noqa: E402

models, SessionLocal, _ = db_tool.open_database()
os.environ["SUDORANK_ALLOWED_ORIGINS"] = "http://localhost:5174"
import uvicorn  # noqa: E402
from app import auth, services  # noqa: E402
from app.main import app  # noqa: E402

db = SessionLocal()
if not db.query(models.User).count():
    users = {n: models.User(username=n, hashed_password=auth.hash_password("demo-pass-123"))
             for n in ["demo_player", "maya", "theo", "priya"]}
    db.add_all(users.values()); db.commit()
    today = services.utc_today()
    times = {3: {"maya": 262, "demo_player": 301, "theo": 355},
             2: {"demo_player": 244, "priya": 270, "maya": 281},
             1: {"theo": 233, "demo_player": 252, "maya": 266, "priya": 340},
             0: {"maya": 228, "theo": 372}}
    for ago, results in times.items():
        puzzle = services.get_or_create_daily_puzzle(db, today - datetime.timedelta(days=ago))
        for name, secs in results.items():
            start = models.utcnow() - datetime.timedelta(days=ago, seconds=secs)
            db.add(models.DailyAttempt(user_id=users[name].id, daily_puzzle_id=puzzle.id, started_at=start,
                   submitted_at=start + datetime.timedelta(seconds=secs), elapsed_seconds=secs, is_correct=True))
    db.commit()
db.close()
uvicorn.run(app, host="127.0.0.1", port=8001, log_level="warning")

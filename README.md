# SudoRank

A competitive daily Sudoku app. Everyone gets the same puzzle each day; the
server times how long it takes you to solve it, and a leaderboard ranks
players by speed. There's also an unlimited, unranked practice mode, and a personal
stats page with solve history and streaks. A new daily puzzle arrives at
midnight UTC, and its numbers aren't sent until you press Start. There are light
and dark themes.

**Current version: 0.5** (midpoint release). See the
[release notes](RELEASE_NOTES.md) for what works, what doesn't yet, and what has
changed since.


## Project structure

```
sudorank/
  backend/                  FastAPI + SQLAlchemy + SQLite API
    app/
      main.py                 app entrypoint, CORS, router wiring
      database.py             engine and session setup
      models.py               tables: User, DailyPuzzle, DailyAttempt, PracticePuzzle
      schemas.py              request/response shapes and input validation
      auth.py                 password hashing (bcrypt) and login tokens
      sudoku.py               puzzle generator, solver, validator
      services.py             daily puzzle, ranking, points, stats
      routers/
        auth_router.py          /api/auth/*         register, login, me, password
        puzzles.py              /api/puzzle/*       daily puzzle, start, submit
        leaderboard.py          /api/leaderboard/*  daily, all-time
        practice.py             /api/practice/*     unranked puzzles
        stats.py                /api/stats/me       history, streaks, today's rank
    tests/                    pytest suite
  frontend/                 React 19 + Vite
    src/
      App.jsx                 which page is showing, and login state
      api.js                  all calls to the backend
      components/             one file per screen, plus the board and curtain
      progress.js             saves unfinished puzzles in the browser
      useElapsedSeconds.js    the on-screen timer
      theme.js                light and dark mode
      format.js, grid.js      small shared helpers
    tests/                    tests for the helpers (npm test)
```

## Running it locally

You need Python 3.10+ and Node 20.19+.

**Backend:**
```bash
cd backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
This starts the API at `http://127.0.0.1:8000` and creates `sudorank.db`
(SQLite) on first run. Interactive API docs are at
`http://127.0.0.1:8000/docs`.

**Frontend** (in a second terminal):
```bash
cd frontend
npm install
npm run dev
```
This starts the app at `http://localhost:5173`. It expects the backend to be
running at `http://127.0.0.1:8000` by default -- copy `.env.example` to
`.env` if you need to point it somewhere else.

## Running the tests

Backend:

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

The tests cover auth, the daily-puzzle start/submit/timing flow, leaderboard
ranking and points, personal stats and streaks, practice mode, input
validation, and the sudoku generator/solver. They run against an isolated
in-memory SQLite database (see `backend/tests/conftest.py`), not your real
`sudorank.db`.

Frontend (time formatting, saved puzzles and theme choice):

```bash
cd frontend
npm test
```

## Configuration

Nothing needs setting to run on your own computer. To host it, set:

| Variable | Purpose |
|---|---|
| `SUDORANK_SECRET_KEY` | Signs logins. Use a long random value. |
| `SUDORANK_ALLOWED_ORIGINS` | Comma-separated web addresses allowed to call the API. |
| `SUDORANK_DATABASE_URL` | Database location (defaults to `sqlite:///./sudorank.db`). |
| `VITE_API_BASE_URL` | Set when building the frontend: where the API lives. |


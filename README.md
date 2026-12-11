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
      database.py             engine and session setup (SQLite or PostgreSQL)
      copy_data.py            moves a SQLite database into PostgreSQL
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
  qa/                       server and browser checks (see qa/README.md)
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

## Using PostgreSQL

SQLite is the default and needs no setup. For hosting, the app also runs on
PostgreSQL. Install the driver and point the app at an empty database:

```bash
cd backend
pip install -r requirements-postgres.txt
export SUDORANK_DATABASE_URL=postgresql://user:password@localhost:5432/sudorank
uvicorn app.main:app
```

The tables are created on first start. To bring your existing players and
results across from SQLite, run this once against the empty PostgreSQL database:

```bash
python -m app.copy_data sudorank.db
```

It copies everything in one step, never changes the SQLite file, and refuses to
run if the PostgreSQL database already has data. `GET /api/health` reports which
database the app is using.

To run the tests on PostgreSQL, create an empty database with `test` in its name
(the tests erase it) and set `SUDORANK_TEST_DATABASE_URL` to it before `pytest`.

## Configuration

Nothing needs setting to run on your own computer. To host it, set:

| Variable | Purpose |
|---|---|
| `SUDORANK_SECRET_KEY` | Signs logins. Use a long random value. |
| `SUDORANK_ALLOWED_ORIGINS` | Comma-separated web addresses allowed to call the API. |
| `SUDORANK_DATABASE_URL` | Database location. Defaults to `sqlite:///./sudorank.db`; a `postgresql://` address uses PostgreSQL. |
| `VITE_API_BASE_URL` | Set when building the frontend: where the API lives. |


# SudoRank

A competitive daily Sudoku app. Everyone gets the same puzzle each day; the
server times how long it takes you to solve it, and a leaderboard ranks
players by speed. There's also an unlimited, unranked practice mode, and a personal
stats page with solve history and streaks. A new daily puzzle arrives at
midnight UTC, and its numbers aren't sent until you press Start. There are light
and dark themes.

**Current version: 1.0.0-rc.1** (release candidate). See the
[release notes](RELEASE_NOTES.md) for what works, what doesn't yet, and what has
changed since.

## Documentation

| | |
|---|---|
| [User guide](docs/USER_GUIDE.md) | What the app is and how to play, with screenshots |
| [Installation and setup](docs/INSTALL.md) | Requirements, installing, running, hosting, every setting |
| [Technical documentation](docs/TECHNICAL.md) | Architecture, data, API, design decisions, maintenance |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Common problems and fixes, known limitations |
| [Release notes](RELEASE_NOTES.md) | What changed in each version |
| [Quality checks](qa/README.md) | How the app is tested |

## Quick start (download and run)

You need [Python 3.10 or newer](https://www.python.org/downloads/) and an internet
connection the first time (to fetch the libraries). You do not need Node.

1. Download `sudorank-v1.0.0-rc.1.zip` from the [Releases page](https://github.com/callumcrossman03-dotcom/SudoRanked/releases) and unzip it.
2. Start it:
   - **macOS / Linux:** open a terminal in the unzipped folder and run `./start.sh`
   - **Windows:** double-click `start.bat` (not yet tested on Windows)
3. Open <http://127.0.0.1:8000>, create an account and play.

Stop it with Ctrl+C. Your players and results are kept in `backend/sudorank.db`
next to the app; back that file up to keep them. Use `PORT=9000 ./start.sh` for a different port.

Working from a clone of this repository instead? Build the web page once, then use
the same start script: `cd frontend && npm install && npm run build`, then `./start.sh`.
The development setup (two servers with live reload) is under
[Running it locally](#running-it-locally).


## Project structure

```
sudorank/
  backend/                  FastAPI + SQLAlchemy + SQLite API
    app/
      main.py                 app entrypoint, CORS, router wiring
      frontend.py             serves the built web page and sets its content-security policy
      middleware.py           request size limit and protective headers
      ratelimit.py            login and practice-puzzle limits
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
  docs/                     user guide, installation, technical documentation, troubleshooting
  qa/                       server and browser checks (see qa/README.md)
  scripts/make_release.sh   builds the download package (release/*.zip)
  start.sh, start.bat       one-step launchers (macOS/Linux, Windows)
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

## Security and reliability

- Passwords are stored as bcrypt hashes and never sent back in any reply.
- Login is limited to 5 wrong passwords per account (per person) every 15 minutes, and 100 wrong
  passwords overall per person. New practice puzzles are limited to 30 a minute per player.
  Limits are kept in the server's memory, so they reset on restart.
- A login for a name that does not exist takes as long as a wrong password, so timing does not reveal who has an account.
- Requests over 64 KB are refused. Replies carry `nosniff`, no-framing and no-referrer headers, and API replies are not cached.
- If the database is down the API answers 503 "try again" instead of crashing, and recovers by itself when
  the database returns. At start-up the server waits for the database instead of failing at once.
- `qa/security_checks.py` tests all of this against a running server.

## Hosting it for other people

The app is one process: `uvicorn app.main:app` serves the API and the built web
page together on one address, so there is no separate web server to set up. For
hosting, set these before starting it:

```bash
export SUDORANK_ENV=production              # refuses to start without a real secret key
export SUDORANK_SECRET_KEY=<48+ random characters>
export SUDORANK_DATABASE_URL=postgresql://...   # recommended when hosted; see above
export SUDORANK_TRUST_PROXY=1               # behind a hosting service's proxy only
export SUDORANK_HSTS=1                      # when the site is reached over HTTPS
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Point the host's health check at `/api/health`. Run a single server process: the
login limits are kept in that process's memory. The page's Google-free fonts and
scripts all come from the same address, and the content-security policy only
allows that.

## Configuration

Nothing needs setting to run on your own computer. To host it, set:

| Variable | Purpose |
|---|---|
| `SUDORANK_ENV` | Set to `production` when hosting. The server then refuses to start without a proper secret key. |
| `SUDORANK_SECRET_KEY` | Signs logins. At least 32 random characters when hosting; make one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. |
| `SUDORANK_TRUST_PROXY` | Set to `1` only behind a hosting service's proxy, so login limits count each person separately instead of counting the proxy. |
| `SUDORANK_HSTS` | Set to `1` when the site is served over HTTPS, to tell browsers to insist on it. |
| `SUDORANK_FRONTEND_DIR` | Where the built web page is (defaults to `frontend/dist`). |
| `SUDORANK_DB_WAIT_SECONDS` | How long to wait for the database at start-up (default 30). |
| `SUDORANK_ALLOWED_ORIGINS` | Comma-separated web addresses allowed to call the API. |
| `SUDORANK_DATABASE_URL` | Database location. Defaults to `sqlite:///./sudorank.db`; a `postgresql://` address uses PostgreSQL. |
| `VITE_API_BASE_URL` | Set when building the frontend: where the API lives. |


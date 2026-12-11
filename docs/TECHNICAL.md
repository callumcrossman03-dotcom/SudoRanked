# SudoRank technical documentation

For developers who need to understand, change or maintain the app. To install and run it,
see [INSTALL.md](INSTALL.md).

## Technology

| Layer | Technology | Why |
|---|---|---|
| Backend | Python 3.10+, **FastAPI**, uvicorn | Typed request validation, automatic API docs at `/docs`, simple to test |
| Data | **SQLAlchemy 2** with **SQLite** (default) or **PostgreSQL** (psycopg 3) | SQLite needs no setup locally; PostgreSQL for hosting |
| Login | **bcrypt** password hashes, **PyJWT** tokens | See [decisions](#important-decisions) |
| Validation | pydantic v2 | Input rules live in `schemas.py` |
| Frontend | **React 19**, **Vite 8**, plain CSS | No UI framework or router: the app is five small pages |
| Fonts | Fontsource packages (Manrope, Space Grotesk, IBM Plex Mono) | Bundled, so no third-party requests |
| Tests | pytest + httpx; Node's built-in test runner; headless Chrome driven over the DevTools protocol | No test frameworks to install on the frontend |

Full dependency lists: `backend/requirements*.txt` and `frontend/package.json`.

## How it fits together

```
Browser                         One server process (uvicorn)                  Database
┌──────────────┐  /api/...   ┌─────────────────────────────────────┐        ┌──────────┐
│ React page   │────────────▶│ middleware: size limit, headers, CORS│        │ SQLite   │
│ (frontend/   │             │ routers: auth, puzzles, practice,    │───────▶│   or     │
│  dist, built)│◀────────────│          leaderboard, stats          │        │ Postgres │
└──────────────┘  JSON       │ services.py (ranking, points, stats) │        └──────────┘
      ▲                      │ sudoku.py (generate, check)          │
      └──── page and files ──│ static files for frontend/dist       │
                             └─────────────────────────────────────┘
```

In production one process serves both the API (`/api/...`) and the built page (everything else).
In development the page runs on Vite's own server (port 5173) and calls the API on port 8000.

### Repository layout

```
backend/app/
  main.py          builds the app: middleware, error handlers, routers, health check, serves the page
  database.py      engine and session; SQLite or PostgreSQL from SUDORANK_DATABASE_URL; start-up wait
  models.py        tables
  schemas.py       request and response shapes, username and password rules
  auth.py          password hashing, token creation and checking, production key check
  ratelimit.py     in-memory limits (login, practice creation)
  middleware.py    request size limit, security headers
  frontend.py      finds frontend/dist, mounts it, builds the content-security policy
  sudoku.py        puzzle generation, solving, checking
  services.py      daily puzzle creation, ranking, points, streaks, stats
  copy_data.py     one-off tool: SQLite to PostgreSQL
  routers/         one file per group of endpoints
backend/tests/     pytest suite (runs on SQLite or PostgreSQL)
frontend/src/
  App.jsx          which page shows, login state, address-hash navigation, cross-tab login sync
  api.js           every request to the backend; token storage; error messages
  components/      one component per page (DailyPuzzle, Practice, Leaderboard, Stats, Account, AuthPanel),
                   plus NavBar, SudokuBoard, CurtainStage, ThemeToggle
  progress.js      saves in-progress boards in the browser (validated on load)
  theme.js         light/dark choice
  format.js, grid.js, useElapsedSeconds.js   small helpers
frontend/tests/    unit tests for the helpers
qa/                server and browser checks, security checks, release check
scripts/           make_release.sh
start.sh, start.bat   launchers
```

## Data model

Four tables (`models.py`):

- **users**: `id`, `username` (unique), `hashed_password`, `created_at`
- **daily_puzzles**: one row per date (`puzzle_date` unique): `puzzle_json` (81 numbers, 0 = blank),
  `solution_json`, `difficulty`
- **daily_attempts**: one per player per day (unique on user + puzzle): `started_at`, `submitted_at`,
  `elapsed_seconds`, `is_correct`, `attempt_count`
- **practice_puzzles**: generated on demand: `puzzle_json`, `solution_json`, `difficulty`

Tables are created automatically on start (`create_all`). There is no migration tool yet.

## API

All under `/api`. Everything except register, login and health needs `Authorization: Bearer <token>`.
Interactive documentation is at `/docs` while the server runs.

| Method and path | Purpose |
|---|---|
| `POST /auth/register` | Create an account (username, password) |
| `POST /auth/login` | Form fields `username`, `password`; returns a token. Rate limited |
| `GET /auth/me` | The logged-in player |
| `POST /auth/password` | Change password; returns a new token, old ones stop working |
| `GET /puzzle/daily` | Today's puzzle state. The numbers are withheld until the player has started |
| `POST /puzzle/daily/start` | Starts the clock (server time). Calling again returns the same attempt |
| `POST /puzzle/daily/submit` | Checks an 81-number grid. Records the time when correct |
| `GET /leaderboard/daily`, `/alltime` | Rankings |
| `POST /practice/new?difficulty=` | New unranked puzzle (easy 42 clues, medium 34, hard 28). Rate limited |
| `POST /practice/{id}/check` | Which entered squares are wrong, how many are empty |
| `GET /stats/me` | Totals, streaks, history |
| `GET /health` | Database check, for hosting services |

Errors are JSON `{"detail": "message"}` (or a list of field problems for invalid input).
`429` means a limit was hit (`Retry-After` says when), `503` means the database is unavailable.

## Important decisions

- **The server owns the clock.** `started_at` and `submitted_at` are stamped by the server;
  the browser's timer is only a display, so editing the page can't change a recorded time.
- **The solution never leaves the server until it's solved**, and the puzzle itself is withheld until the
  player presses Start, which is what lets the curtains hide it.
- **Daily puzzles are made lazily:** the first request on a new UTC day generates and stores the puzzle; a
  uniqueness constraint settles races so everyone gets the same one.
- **Every puzzle has exactly one solution** (checked at generation), so ranking by speed is fair.
- **Rankings and points are computed on request** from the attempts (`services.ranked_boards`) rather than stored,
  so leaderboards and stats cannot disagree. Points: 100 for first, minus 10 per place, minimum 10.
- **Login tokens** are JWTs valid for one day. Each carries a fingerprint of the password hash, so changing a
  password invalidates every older token without a server-side session table.
- **bcrypt is used directly** (passlib does not work with bcrypt 4.1+). Passwords are limited to 72 bytes,
  bcrypt's own limit, checked in bytes so accented characters can't slip past it.
- **Usernames are restricted** to letters, numbers, `. _ -` and single spaces, because invisible and lookalike
  characters let one person imitate another on a leaderboard.
- **PyJWT, not python-jose,** because python-jose has unfixed security advisories.
- **One process, one address in production:** the backend serves the built page, so there is no CORS setup,
  no second server, and the page can have a strict content-security policy.
- **Hash-based navigation** (`#leaderboard`) instead of a router library: five pages don't need one, and
  Back and refresh work.
- **Practice puzzles are deleted after 30 days** (checked at most hourly, when someone creates one), so the table doesn't grow forever.
- **Limits are in memory.** Simple and enough for one process; shared storage would be needed to scale out.
- **Fonts and scripts are all first-party** so the app works offline and sends visitors' details nowhere.

## Security measures (summary)

Rate limits on login and practice creation; equal-time login for unknown names; request size cap (64 KB);
`nosniff`, no-framing, no-referrer, no-store headers; content-security policy and optional HSTS for the page;
production mode refuses a weak secret key; error replies never echo input; dependency audits clean at release.
Tests: `backend/tests/test_security.py` and `qa/security_checks.py`.

## Testing

| What | Command | Count |
|---|---|---|
| Backend unit and API tests | `cd backend && pytest` | 128 (+2 for PostgreSQL only) |
| Same on PostgreSQL | `SUDORANK_TEST_DATABASE_URL=postgresql://.../sudorank_test pytest` | 130 |
| Frontend helpers | `cd frontend && npm test` | 11 |
| Lint | `cd frontend && npm run lint` | |
| Server and input checks, 40 simultaneous players | `cd backend && ./venv/bin/python ../qa/api_checks.py` | 48 |
| Security checks | `./venv/bin/python ../qa/security_checks.py` | 21 |
| Browser workflows | `cd qa/browser && node ui.mjs` | 31 |
| Dark mode, contrast and layout | `node theme.mjs` | 11 |
| Release package | `qa/fresh_install_check.sh release/<zip>` | |

The backend tests use an in-memory database and erase it between tests. The test setup refuses to run on
a database whose name does not contain "test".

## Common maintenance tasks

- **Add an endpoint:** create or extend a file in `routers/`, add request/response models to `schemas.py`,
  put shared logic in `services.py`, add tests in `backend/tests`, register the router in `main.py`.
- **Change the scoring:** `services.points_for_rank`. Leaderboards and stats update on the next request.
- **Change difficulty:** `DIFFICULTY_CLUES` in `sudoku.py`. The daily puzzle uses "medium" (`get_or_create_daily_puzzle`).
- **Change the limits:** constants at the bottom of `ratelimit.py` and `MAX_BODY_BYTES` in `middleware.py`.
- **Change the table design:** edit `models.py`, but `create_all` will not alter existing tables. Add a migration tool
  (Alembic) first, or write a one-off script.
- **Upgrade dependencies:** edit the pinned versions, run all test suites, and run `pip-audit` and `npm audit`.
- **Make a release:** update the version in `frontend/package.json` and `app/main.py`, update `RELEASE_NOTES.md`,
  run `./scripts/make_release.sh` and `qa/fresh_install_check.sh`, tag, and attach the zip to a GitHub release.

## Known technical limitations

- No migration tool; no account recovery; no email.
- Limits are per process; one server process only.
- Token stored in `localStorage` (readable by any script that runs on the page; the content-security policy
  and the absence of raw-HTML rendering are what protect it).
- The daily puzzle is generated inside the first request of each day, so that visitor waits a little longer.
- Tested in Chrome on macOS (and the page loads correctly in Firefox on macOS). Not tested on Windows, Linux, Safari, or Python before 3.14.

# Installing and running SudoRank

Three ways to run it, from easiest to most involved:

1. [Download and run](#1-download-and-run-recommended) (needs Python only)
2. [From the source code](#2-from-the-source-code) (to change the app)
3. [Hosting it for other people](#3-hosting-it-for-other-people)

## System requirements

| | |
|---|---|
| Operating system | Developed and tested on macOS. Linux should work. Windows has a launcher (`start.bat`) that has not been tested. |
| Python | 3.10 or newer (tested on 3.14). Get it at <https://www.python.org/downloads/> |
| Internet | Needed once, to download the libraries on first run |
| Browser | A current Chrome, Edge, Firefox or Safari (tested on Chrome) |
| Disk | About 100 MB (most of it the libraries) |
| Node.js | **Only** to work from source (20.19 or 22.12 and newer; tested on 24; the `qa/` browser scripts need 22+). Not needed for the download. |

## 1. Download and run (recommended)

1. Download `sudorank-v1.0.0-rc.1.zip` from the
   [Releases page](https://github.com/callumcrossman03-dotcom/SudoRanked/releases) and unzip it.
2. Start it:
   - **macOS / Linux:** in a terminal, `cd` into the unzipped folder and run `./start.sh`
   - **Windows:** double-click `start.bat`
3. Open <http://127.0.0.1:8000> in your browser.

The first run creates its own private Python environment inside the folder and downloads the
libraries (about 15 seconds). After that it starts in about a second. Stop it with **Ctrl+C**.

Useful details:

- **Your data** (accounts and results) is the file `backend/sudorank.db`. Copy it to back it up. Deleting it starts fresh.
- **A different port:** `PORT=9000 ./start.sh` (Windows: `set PORT=9000` first).
- **Only you can reach it** by default: it listens on `127.0.0.1`. See "Hosting" to share it.
- **Updating:** unzip the new version somewhere, copy your old `backend/sudorank.db` into its `backend` folder, start it.

## 2. From the source code

```bash
git clone https://github.com/callumcrossman03-dotcom/SudoRanked.git
cd SudoRanked
```

**Quick way (one server):** build the page once, then use the same launcher as above.

```bash
cd frontend && npm install && npm run build && cd ..
./start.sh
```

**Developer way (two servers with live reload):**

```bash
# Terminal 1: the API
cd backend
python3 -m venv venv
source venv/bin/activate              # Windows: venv\Scripts\activate
pip install -r requirements-dev.txt   # includes pytest
uvicorn app.main:app --reload         # http://127.0.0.1:8000

# Terminal 2: the web page
cd frontend
npm install
npm run dev                           # http://localhost:5173
```

In this mode use the page at port **5173**; it talks to the API at port 8000. If your API is
elsewhere, copy `frontend/.env.example` to `frontend/.env` and edit `VITE_API_BASE_URL`.

**Run the tests:**

```bash
cd backend && pytest                  # 125 tests
cd frontend && npm test && npm run lint
```

The browser and server checks in `qa/` are described in [qa/README.md](../qa/README.md).

**Build the download package:** `./scripts/make_release.sh` (runs the tests first), output in `release/`.

## 3. Hosting it for other people

SudoRank is a single program, so any host that can run a Python web process will do.

```bash
cd backend
pip install -r requirements-postgres.txt        # adds the PostgreSQL driver
export SUDORANK_ENV=production
export SUDORANK_SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(48))")
export SUDORANK_DATABASE_URL=postgresql://user:password@host:5432/sudorank
export SUDORANK_TRUST_PROXY=1                   # only behind the host's proxy
export SUDORANK_HSTS=1                          # only when served over HTTPS
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Keep the secret key somewhere safe and **use the same one on every restart**, or everyone is logged out.
Use the host's health check on `/api/health`. Run **one** server process only (the login limits are kept in memory).
Moving existing data from SQLite: `python -m app.copy_data path/to/sudorank.db` (see the README).

SQLite works too, but only if the host keeps the `backend/sudorank.db` file between restarts, which many hosts don't.
This has been tested with PostgreSQL 16 on a local machine, not yet on a hosting service.

## Configuration reference

All settings are environment variables. None is required to run locally.

| Variable | Default | Purpose |
|---|---|---|
| `SUDORANK_ENV` | (unset) | `production` makes the server refuse to start without a proper secret key |
| `SUDORANK_SECRET_KEY` | built-in development key | Signs logins. 32+ random characters when hosting |
| `SUDORANK_DATABASE_URL` | `sqlite:///./sudorank.db` | Database location; `postgres://` and `postgresql://` addresses work |
| `SUDORANK_DB_WAIT_SECONDS` | 30 | How long to wait for the database at start-up |
| `SUDORANK_ALLOWED_ORIGINS` | the Vite dev addresses | Pages allowed to call the API from other addresses (only for separate hosting) |
| `SUDORANK_TRUST_PROXY` | off | `1` behind a proxy, so limits count each visitor separately |
| `SUDORANK_HSTS` | off | `1` when served over HTTPS |
| `SUDORANK_FRONTEND_DIR` | `frontend/dist` | Where the built page is |
| `PORT` | 8000 | Used by `start.sh` and `start.bat` |
| `VITE_API_BASE_URL` | same address (production), `127.0.0.1:8000` (dev) | Build-time: where the page finds the API |

Problems? See [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

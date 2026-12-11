# Troubleshooting

## Starting the app

| Problem | What to do |
|---|---|
| `Python 3.10 or newer is needed; found Python 3.9.x` | Install a newer Python from <https://www.python.org/downloads/>. On macOS the built-in Python is too old. |
| `Could not install the required packages` | The first run needs internet. Check your connection (or a proxy/firewall) and run `./start.sh` again. |
| `Port 8000 is already in use` | SudoRank may already be running (check for another terminal or browser tab). Otherwise use another port: `PORT=9000 ./start.sh`, then open that port. |
| `./start.sh: Permission denied` | Run `chmod +x start.sh` once, or start it with `sh start.sh`. |
| `start.bat` closes straight away or fails | `start.bat` has not been tested on Windows. Open Command Prompt in the folder and run it there to see the message; make sure Python 3.10+ is installed and on your PATH. You can also follow the manual steps in [INSTALL.md](INSTALL.md). |
| Page says "frontend/dist is missing" or only the API works | You are running from the source code without building the page: `cd frontend && npm install && npm run build`. The download already includes it. |
| Server stops with `SUDORANK_SECRET_KEY must be set` | `SUDORANK_ENV=production` is on. Set a secret key of 32+ random characters (see INSTALL.md), or turn production mode off for local use. |
| Server stops with `Could not reach the ... database` | `SUDORANK_DATABASE_URL` is wrong or the database is not running. The server waits 30 seconds first (`SUDORANK_DB_WAIT_SECONDS`). |

## Using the app

| Problem | What to do |
|---|---|
| "Incorrect username or password" | Check capitals in the password (the username ignores them). There is no password reset. |
| "Too many login attempts. Try again in N minutes." | Five wrong passwords lock that account for 15 minutes **for you**; other people are not affected. Wait, then try again with the right password. |
| "Usernames are 3 to 32 characters..." | Use letters A-Z, numbers, dots, dashes, underscores and single spaces only. |
| "Your session expired" | Logins last one day, and a password change logs out other devices. Log in again. |
| "Can't reach the server" or "SudoRank can't reach its database right now" | The server is stopped or its database is down. Restart it (or wait: the page can simply retry). Your entries are kept. |
| I started the puzzle but left; my time is huge | The clock runs on the server from the moment you pressed Start, even if you close the tab. This keeps it fair. You get one ranked attempt a day. |
| "Not quite: at least one number is wrong" | The board is full but something is wrong. The daily doesn't say which square. Practice mode's **Check solution** does. |
| "The board isn't full yet" | Some squares are still empty. Fill them all, then submit. |
| "That puzzle's day has ended" | The clock passed midnight UTC. Refresh the page to play the new day's puzzle. |
| The timer looks wrong | The on-screen timer is only a display and follows the server's start time; the recorded time is always the server's. |
| Page is blank | Refresh. If it persists, clear this site's data in your browser (it may hold damaged saved boards) and log in again. |
| Practice progress is gone | It is stored in the browser you used; a different browser, or clearing site data, loses it. |
| Layout looks odd on a small phone | Supported down to 320 px wide; tell us the device and browser if not. |

## Data

| Problem | What to do |
|---|---|
| Where are my accounts and results? | `backend/sudorank.db` (SQLite). Copy it to back up. |
| Start again with no data | Stop the app and delete `backend/sudorank.db`. |
| Move to PostgreSQL | See "Using PostgreSQL" in the README; `python -m app.copy_data` copies everything safely, and refuses to copy into a database that already has data. |

## Developing

| Problem | What to do |
|---|---|
| Frontend in dev mode shows network errors | The API must be running on port 8000 (`uvicorn app.main:app --reload`), and you must open the page on port **5173**. |
| `npm run build` fails with an engines warning | Vite 8 needs Node 20.19+ or 22.12+. |
| `pytest` says "Refusing to run: the test database's name must contain 'test'" | `SUDORANK_TEST_DATABASE_URL` points at a database that the tests would erase. Use a database named like `sudorank_test`. |
| QA scripts say "... is already in use; refusing to test against it" | A previous run's server is still shutting down, or you are running the app on that port. Wait a few seconds or stop it; the scripts use ports 8001, 8002, 8003, 5174 and 9333. |
| Port 5173 or 8000 is busy | Another dev server is running; stop it or use `--port`. |
| Tests pass on SQLite but fail on PostgreSQL | Run the suite against PostgreSQL (see TECHNICAL.md); SQLite does not enforce foreign keys. |
| `pip-audit` or `npm audit` reports something | Check whether the affected code path is used, update the pinned version, and run all tests. |

## Still stuck?

Open an issue at <https://github.com/callumcrossman03-dotcom/SudoRanked/issues> and include: your operating system,
Python version (`python3 --version`), browser, what you did, and the message shown (and the terminal output if the
server printed an error). Please don't include passwords.

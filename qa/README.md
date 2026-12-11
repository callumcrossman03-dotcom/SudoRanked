# Quality checks

Scripts that test the running app, as opposed to the unit tests in
`backend/tests`. They use a throwaway database and never touch `sudorank.db`.

## Server checks

Invalid and unexpected requests, and 40 players using the app at once:

```bash
cd backend
./venv/bin/python ../qa/api_checks.py
```

Exits with an error if anything fails or the server logs a crash.

## Browser checks

Real workflows in headless Chrome: sign-up, a full solve, two tabs, a lost
connection, a wrong computer clock, Back and refresh, dark mode, text contrast
and header layout at phone widths.

```bash
cd frontend && npm install        # once
cd ../qa/browser
node ui.mjs                       # workflows
node theme.mjs                    # dark mode and layout
```

Needs Node 22 or newer and Google Chrome (set `CHROME_PATH` if it is not in the
usual place on macOS). Each script starts and stops its own backend (port 8001),
frontend (port 5174) and browser (port 9333), and refuses to run if one of those
ports is already in use. Pass a folder as the first argument to save screenshots.

## Using PostgreSQL

Both sets of checks can run against PostgreSQL. Create an empty database whose
name contains `qa` or `test` -- it is erased each time -- and set:

```bash
export SUDORANK_QA_DATABASE_URL=postgresql://user@localhost:5432/sudorank_qa
```

## Testing an unzipped release

To run the browser workflows against a copy that is already running (for example the
release zip, unzipped and started with `start.sh`), point the script at it. Create an
account named `demo_player` with password `demo-pass-123` in it first, and give the path
of its database so the script can read today's solution:

```bash
SUDORANK_QA_TARGET=http://127.0.0.1:8000 \
SUDORANK_QA_DATABASE_URL=sqlite:////full/path/to/backend/sudorank.db \
    node ui.mjs
```

Use a copy with an empty database: the tests create accounts and solve today's puzzle.

## Checking the documentation

```bash
python qa/check_docs.py
```

Checks that every link and image in the README, release notes and `docs/` points at a file
(and, for `#heading` links, a heading) that exists. It does not fetch web addresses.

## Checking a release package

```bash
qa/fresh_install_check.sh release/sudorank-v1.0.0.zip
```

Unzips the package into an empty temporary folder and starts it the way a new user
would (needs internet for the first run). Checks the page, its files, the protective
headers, sign-up, login, the daily puzzle, and that data survives a restart.
`scripts/make_release.sh` builds the package.

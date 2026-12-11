# SudoRank release notes

# SudoRank v1.0.0 -- first full release

SudoRank is a daily competitive Sudoku: everyone gets the same puzzle each day, the server
times the solve, and daily and all-time leaderboards rank players. It also has unranked practice
puzzles, personal stats with streaks, and light and dark themes.

## Install

Download `sudorank-v1.0.0.zip` from the Releases page, unzip it, and run `./start.sh`
(macOS and Linux) or `start.bat` (Windows). It needs Python 3.10 or newer; no Node. Full steps,
every setting and the PostgreSQL option are in `docs/INSTALL.md`.

## What is in 1.0.0

- **Play:** one shared daily puzzle with a unique solution, numbers withheld until you press Start,
  timed by the server so the browser cannot report a time; unlimited easy, medium and hard practice
- **Compete:** daily leaderboard by solve time, all-time leaderboard by points, personal history and streaks
- **Accounts:** sign-up, login, password change; passwords hashed with bcrypt
- **Hosting:** one program serves the page and the API; SQLite by default, PostgreSQL optional;
  production mode, rate limits, protective headers and a content-security policy
- **Documentation:** user guide, installation, technical documentation and troubleshooting in `docs/`

## How it was tested

- 128 backend tests (130 on PostgreSQL), 11 frontend tests
- 48 server input and load checks (SQLite and PostgreSQL), 21 security checks
- 31 browser workflows in light mode, dark mode and on PostgreSQL; 11 layout and contrast checks
- A fresh install of the exact zip into an empty folder, including a restart
- Dependency audits for the web and Python libraries report nothing
- Documentation links checked (`qa/check_docs.py`)

## Known limitations

- No password reset and no email of any kind
- Anyone can create unlimited accounts
- Login and request limits are kept in memory, so run a single server process
- The login token is kept in the browser's local storage
- Tested on macOS with Chrome (page load only in Firefox). Not tested on Windows (including
  `start.bat`), Linux, Safari, real phones, or Python 3.10-3.13 (tested on 3.14)
- No hosted public demo; it is run on your own computer or server

## Changes since 1.0.0-rc.2

Only the version number and documentation (a documentation link checker was added and wording
that referred to a release candidate was removed). The program itself is unchanged from rc.2.

---

# SudoRank v1.0.0-rc.2 -- release candidate 2

Final-polish release. Nothing major is new; it fixes rough edges found in a last round of
testing and review, and tidies the code.

## What changed since rc.1

- **Clearer messages when submitting the daily puzzle.** An unfinished board now says how many
  squares are empty (and no longer counts as an attempt); a full but wrong board says a number is wrong.
- **Practice: no more losing a puzzle by accident.** "New puzzle" asks first when you have typed numbers in.
- **Page titles.** The browser tab and history now say which page you are on.
- **Sign-up explains the game** in one sentence.
- **Housekeeping:** practice puzzles older than 30 days are deleted automatically; unused code and
  test leftovers removed; documentation and test counts brought up to date.

## Tested

- 128 backend tests (130 on PostgreSQL), 11 frontend tests, 48 input and load checks (SQLite and PostgreSQL),
  21 security checks, 31 browser workflows (light mode, dark mode and PostgreSQL), 11 layout and contrast checks
- Fresh install of the zip into an empty folder, first run and restart
- The page also loads correctly in Firefox. Not tested on Windows, Linux, Safari, real phones, or Python 3.10-3.13

## Known limitations

Same as rc.1 (below). One removed: a "New puzzle" no longer discards practice entries without asking.

---

# SudoRank v1.0.0-rc.1 -- release candidate

The first version meant to be run by someone other than the developer: download,
unzip, run one command. It is a *candidate*: everything below has been tested,
but it has not yet had the final round of polish.

## How to run it

See "Quick start" in the README. Needs Python 3.10+; no Node. `./start.sh` (macOS,
Linux) or `start.bat` (Windows, untested) creates its own environment on first run,
then serves the whole app at <http://127.0.0.1:8000>.

## What is new in this release

- **One program, one command.** The backend serves the built web page, so the
  download is a single zip with no separate web server or Node install
- **Works offline and keeps visitors private.** Fonts are bundled instead of loaded
  from Google
- **Strict content-security policy** on the page (only this server's files and its own
  one inline script), plus optional HSTS for HTTPS hosting
- Everything in the "Since v0.5" list below: dark mode, PostgreSQL support, security
  and reliability work, and the testing fixes

## Tested

- Fresh install from the zip on a clean folder: first run, restart, data kept
- All 125 backend tests (plus 2 PostgreSQL-only), 11 frontend tests, 48 + 21 server
  checks and 28 browser checks (see `qa/README.md`)
- Browser: macOS, headless Chrome. Not tested on Windows, Linux, Safari, Firefox,
  real phones, or Python 3.10-3.13 (tested on 3.14)

## Known limitations

- No password reset; no email of any kind
- Sign-ups and login limits are per server process (in memory), so run one process
- The login token lives in the browser's local storage
- Anyone can create unlimited accounts
- No hosted public demo yet: running it needs the steps above
- Windows launcher and the PostgreSQL option have only been tested on macOS

---

## Changes since v0.5 (testing, integration and security sprints)

New:

- Dark mode, chosen with the button in the header
- PostgreSQL support for hosting, with a tool to copy an existing SQLite database across

Security and reliability:

- Login is limited after repeated wrong passwords; practice puzzle creation is limited per player
- Logins for names that do not exist take as long as wrong passwords
- Oversized requests are refused; replies carry protective headers and are not cached
- Hosting in production mode refuses to start without a proper secret key
- A database outage now gives a clear "try again" reply instead of an error, and the app
  recovers on its own; at start-up it waits for the database
- Replaced the `python-jose` login library, which has an unfixed security advisory, with PyJWT;
  updated the build tool Vite. Both dependency audits now report nothing

Fixed:

- Two tabs: a tab could show one player while acting as another, or mark a
  puzzle solved with an empty board
- Usernames could imitate another player using invisible characters or doubled
  spaces. New names are limited to letters A-Z, numbers, spaces and `. _ -`
  (existing accounts are unaffected)
- Some malformed input crashed the server, and error replies repeated passwords
- The on-screen timer was wrong if the computer's clock was wrong
- Header labels were unreadable under the mouse
- Back and refresh now keep your page; login ignores capitals; leaderboard times
  read as minutes and seconds; damaged saved data no longer blanks the page

Correction: the v0.5 notes below say the layout was checked down to 320px. That
check was faulty, and the header did overflow at 320px. It is fixed and the check
corrected.

# SudoRank v0.5 -- midpoint release

A daily competitive Sudoku: everyone gets the same puzzle, the server times the
solve, and leaderboards rank players. Runs locally (see the README).

## Feature status against the original plan

### Complete

| Planned | Notes |
|---|---|
| One shared daily puzzle with a unique solution, reset at UTC midnight | Numbers are withheld until the player's clock starts |
| Accounts and secure login | bcrypt hashing; password can be changed |
| Server-verified timing | The browser never reports a time |
| Solving grid with submit and validation | Mouse and keyboard |
| Daily leaderboard by solve time | |
| All-time points leaderboard | Ties share a rank |
| Unlimited practice mode | Easy, medium, hard; progress is kept |
| Personal stats and history | |
| Streak tracking | |

### Partially complete

| Feature | What is missing |
|---|---|
| Account recovery | A password can be changed while logged in, but not reset if forgotten |
| Phone support | Layout fits narrow screens; not yet tested on a physical phone |
| Deployment readiness | Settings come from the environment, but nothing is hosted |

### Not implemented

- Public deployment to a live URL (stretch goal)
- Live leaderboard updates over WebSockets (stretch goal)
- Difficulty selection for the daily puzzle

## New since Sprint 5

- Change your password from the account page (click your username)
- The practice puzzle survives tab switches and refreshes
- Usernames can no longer be blank or differ only by capitals or spaces
- Tied players share an all-time rank
- A solved daily board shows filled in on any device

Anyone already logged in has to sign in once after updating.

## How this release was tested

- 71 automated backend tests.
- 52 scripted checks in headless Chrome, including layout at widths from 900px
  down to 320px.
- A fresh clone installed from scratch (macOS, Python 3.14, Node 24), then
  started on an empty database and played through once.
- Not tested: Windows or Linux, Python older than 3.14, Safari, Firefox, or a
  physical phone.

## Known limitations

- A second account can be used to preview the day's puzzle.
- No limit on repeated login attempts.
- Unfinished puzzles are saved in one browser, not across devices.
- Logins last one day.
- Practice puzzles accumulate in the database and are never cleared.
- The frontend has no automated tests.

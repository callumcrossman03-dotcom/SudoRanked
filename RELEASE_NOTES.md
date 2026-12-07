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

Anyone already logged in has to sign in once after updating.

## Known limitations

- A second account can be used to preview the day's puzzle.
- No limit on repeated login attempts.
- Unfinished puzzles are saved in one browser, not across devices.
- Logins last one day.
- Practice puzzles accumulate in the database and are never cleared.
- The frontend has no automated tests.

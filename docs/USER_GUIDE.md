# SudoRank user guide

## What SudoRank is

SudoRank is a daily Sudoku race. Every player gets **the same puzzle each day**. The server
times how long you take to solve it, and a leaderboard ranks everyone by speed. There is also
an unlimited **practice** mode that is not ranked, and a **stats** page that tracks your
history and streaks.

The point is to make solving a puzzle a small daily competition: fastest correct solve wins
the day, and points add up on an all-time leaderboard.

(The screenshots below show made-up sample players.)

## Getting started

1. Open the app (see [INSTALL.md](INSTALL.md) if you need to start it). You land on the login page.
2. Choose **Create an account**.
   - **Username:** 3 to 32 characters. Letters A-Z, numbers, dots, dashes, underscores and single spaces.
   - **Password:** at least 6 characters.
3. You are signed in and taken to today's puzzle.

![Login page](images/login.png)

To come back later, use **Log in**. Capital letters in your username don't matter (`Maya` and `maya` are one account).
After five wrong passwords you must wait 15 minutes before trying again.

## The daily puzzle

Open **Daily**. Today's puzzle is hidden behind curtains so nobody gets a head start.

![Daily puzzle before starting](images/daily-curtains.png)

1. Press **Start today's puzzle**. The curtains open and **your clock starts**. The server keeps
   the time, not your browser, so refreshing the page does not reset it, and closing the tab
   does not pause it.
2. Fill in the empty squares. Click a square and type 1-9, or move with the arrow keys.
   Backspace or Delete clears a square. The numbers that came with the puzzle can't be changed.
3. Press **Submit solution** when the board is full.
   - If it is right, you see your time and where you rank.
   - If the board isn't full yet, you are told how many squares are still empty. This doesn't count as an attempt.
   - If it is full but wrong, you see "Not quite: at least one number is wrong" and can keep trying. The clock keeps
     running, and the message does not say which squares are wrong.

![Playing the daily puzzle](images/daily-playing.png)

What you've typed is saved in your browser, so a refresh or switching tabs doesn't lose it (the clock keeps running).

You only get one ranked attempt per day. Once solved, the puzzle shows your solution and time.

![After solving](images/daily-solved.png)

A new puzzle arrives at **midnight UTC** (for everyone, wherever they are). If you leave the
page open past midnight and submit, you'll be asked to refresh to play the new day's puzzle.

## Practice mode

**Practice** gives unlimited, unranked puzzles for warming up. Pick **Easy**, **Medium** or
**Hard** (more empty squares on harder levels), then press **Start** or **New puzzle**.
**Check solution** tells you whether anything you've entered is wrong (wrong squares are highlighted)
and how many are still empty. Unlike the daily, practice is not timed and checking is free.

![Practice mode](images/practice.png)

Your practice board is saved in your browser, so you can leave and come back. Pressing
**New puzzle** after you've typed numbers asks you to confirm before replacing it. You can create at most 30 practice puzzles per minute.

## Leaderboards

**Leaderboard** has two views:

- **Today:** everyone who solved today's puzzle, fastest first, with time and points.
- **All-time:** total points over all days, with how many days each player has played.

![Today's leaderboard](images/leaderboard-today.png)

**Points:** 1st place earns 100, 2nd 90, 3rd 80, and so on, down to a minimum of 10 for anyone
who finishes. Players with equal totals share a rank.

![All-time leaderboard](images/leaderboard-alltime.png)

## My stats

**My stats** shows your current streak, longest streak, puzzles solved, total points, best and
average time, and a history of every day you solved with your rank.

A **streak** counts consecutive days you solved the daily puzzle. Yesterday's streak stays alive
until midnight UTC today, so you still have time to solve today's puzzle.

![My stats](images/my-stats.png)

## Account and settings

- **Change your password:** click your username in the header, enter your current and a new password.
  Other devices where you were logged in are logged out.
- **Dark or light mode:** use the sun/moon button in the header. It follows your computer's
  setting until you choose, and remembers your choice.
- **Log out:** the button at the top right.

![Account page](images/account.png)

![Dark mode](images/dark-mode.png)

## Fair play

All timing is done on the server. The answer is never sent to your browser until you've solved
the puzzle, so there is nothing to look up. Times can't be edited from the browser.

## Known limitations

- There is no "forgot my password" option. If you lose your password the account can't be recovered.
- Your practice progress is stored in the browser you used, not on your account.
- The daily puzzle always has the same difficulty (medium).
- One ranked attempt per day: you can't restart the clock.
- Usernames can't contain accented or non-Latin letters.
- Tested in Chrome on macOS; the page also loads correctly in Firefox. Other browsers and real phones have not been tested.

Something not working? See [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

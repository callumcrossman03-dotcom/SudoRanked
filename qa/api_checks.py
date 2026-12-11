"""
Server checks: invalid and unexpected requests, and many players at once, sent to a
real server running on a throwaway database. Each case states the expected result
before it runs.

    cd backend && ./venv/bin/python ../qa/api_checks.py

Uses a temporary SQLite file. To check PostgreSQL, point it at an empty database
whose name contains "test" or "qa" (it is erased first):

    SUDORANK_QA_DATABASE_URL=postgresql://user@localhost:5433/sudorank_qa \\
        ./venv/bin/python ../qa/api_checks.py
"""
import json, os, subprocess, sys, tempfile, time
import urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(HERE, "..", "backend")
PORT = 8002
BASE = f"http://127.0.0.1:{PORT}"
workdir = tempfile.mkdtemp()
log = open(os.path.join(workdir, "server.log"), "w")

sys.path.insert(0, HERE)
import db_tool  # noqa: E402

DB_URL = db_tool.database_url()
db_env = {**os.environ, "SUDORANK_QA_DATABASE_URL": DB_URL}
subprocess.run([sys.executable, os.path.join(HERE, "db_tool.py"), "reset"], check=True, env=db_env)

try:
    urllib.request.urlopen(BASE + "/api/health", timeout=1)
    sys.exit(f"Something is already listening on {PORT}; not testing against it.")
except urllib.error.URLError:
    pass

server = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT)],
    cwd=BACKEND, env={**os.environ, "SUDORANK_DATABASE_URL": DB_URL, "PYTHONDONTWRITEBYTECODE": "1"},
    stdout=log, stderr=subprocess.STDOUT,
)


def call(method, path, body=None, form=None, token=None, raw=None):
    headers, data = {}, None
    if body is not None:
        data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
    if raw is not None:
        data, headers["Content-Type"] = raw, "application/json"
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, json.loads(response.read() or "null")
    except urllib.error.HTTPError as error:
        text = error.read().decode()
        try:
            return error.code, json.loads(text)
        except ValueError:
            return error.code, text


results = []


def case(area, name, expected, passed, actual):
    results.append(passed)
    print(f"{'PASS' if passed else 'FAIL'} | {area} | {name} | expected: {expected} | actual: {actual}")


def describe(status, data):
    detail = data.get("detail") if isinstance(data, dict) else None
    if isinstance(detail, list):
        detail = "; ".join(d.get("msg", "") for d in detail)
    return f"{status}" + (f" {str(detail)[:90]!r}" if detail else "")


def register(name, password="secret-pass"):
    return call("POST", "/api/auth/register", {"username": name, "password": password})


def login(name, password="secret-pass"):
    return call("POST", "/api/auth/login", form={"username": name, "password": password})


try:
    for _ in range(100):
        try:
            call("GET", "/api/health")
            break
        except urllib.error.URLError:
            time.sleep(0.1)

    def rejected(area, name, response):
        status, data = response
        case(area, name, "rejected with a 4xx message", 400 <= status < 500, describe(status, data))

    def expect(area, name, want, response):
        status, data = response
        case(area, name, str(want), status == want, describe(status, data))

    A = "Sign-up"
    expect(A, "valid account", 201, register("maya"))
    rejected(A, "same name, different capitals (MAYA)", register("MAYA"))
    rejected(A, "two-character name", register("ab"))
    rejected(A, "name of only spaces", register("     "))
    rejected(A, "name of only invisible zero-width characters", register("​​​"))
    rejected(A, "copy of 'maya' with an invisible character added", register("maya​"))
    register("ana lee")
    rejected(A, "copy of 'ana lee' with a double space (looks identical on screen)", register("ana  lee"))
    register("Émile")
    rejected(A, "copy of 'Emile' (accented E) in lower case", register("émile"))
    rejected(A, "name containing a line break", register("abc\ndef"))
    rejected(A, "33-character name", register("x" * 33))
    rejected(A, "5-character password", register("shortpw", "12345"))
    rejected(A, "100-character password", register("longpw", "p" * 100))
    status, data = register("nulpass", "abc\u0000defgh")
    case(A, "password containing a null character", "no server error", status < 500, describe(status, data))
    status, data = call("POST", "/api/auth/register", raw=b'{"username":"bad\\ud800name","password":"secret-pass"}')
    case(A, "name containing a broken Unicode character", "rejected with a 4xx message", 400 <= status < 500, describe(status, data))
    status, data = call("POST", "/api/auth/register", raw=b'{"username":"surrogate","password":"secret\\ud800pass"}')
    case(A, "password containing a broken Unicode character", "rejected with a 4xx message", 400 <= status < 500, describe(status, data))
    rejected(A, "body that is not JSON", call("POST", "/api/auth/register", raw=b"hello"))
    rejected(A, "empty request", call("POST", "/api/auth/register"))

    A = "Login"
    status, data = login("maya")
    token = data.get("access_token") if status == 200 else None
    case(A, "correct password", "200 and a token", bool(token), str(status))
    expect(A, "wrong password", 401, login("maya", "wrong-pass"))
    expect(A, "unknown user", 401, login("nobody"))
    expect(A, "SQL injection text as the name", 401, login("' OR 1=1 --"))
    expect(A, "name typed with a capital (Maya), as phones do", 200, login("Maya"))
    expect(A, "very long password", 401, login("maya", "p" * 5000))
    expect(A, "no token on a private page", 401, call("GET", "/api/stats/me"))
    expect(A, "forged token", 401, call("GET", "/api/stats/me", token="abc.def.ghi"))

    A = "Daily puzzle"
    status, data = call("GET", "/api/puzzle/daily", token=token)
    case(A, "numbers hidden before Start", "no grid", data.get("grid") is None and data.get("solution") is None, f"grid={data.get('grid')}")
    today = data["puzzle_date"]
    expect(A, "submit before Start", 400, call("POST", "/api/puzzle/daily/submit", {"grid": [0] * 81}, token=token))
    _, first = call("POST", "/api/puzzle/daily/start", token=token)
    time.sleep(0.3)
    _, second = call("POST", "/api/puzzle/daily/start", token=token)
    case(A, "pressing Start twice", "clock is not reset", first["started_at"] == second["started_at"], "same start time" if first["started_at"] == second["started_at"] else "clock changed")
    for label, grid in [("80 cells", [0] * 80), ("82 cells", [0] * 82), ("a 10 in a cell", [10] + [0] * 80),
                        ("a negative number", [-1] + [0] * 80), ("letters", ["a"] * 81), ("a decimal", [1.5] + [0] * 80)]:
        rejected(A, f"answer with {label}", call("POST", "/api/puzzle/daily/submit", {"grid": grid}, token=token))
    status, data = call("POST", "/api/puzzle/daily/submit", {"grid": first["grid"]}, token=token)
    case(A, "unfinished answer", "marked not correct", status == 200 and data["is_correct"] is False, data.get("message"))
    expect(A, "answer for a past day's puzzle", 400, call("POST", "/api/puzzle/daily/submit", {"grid": first["grid"], "puzzle_date": "2020-01-01"}, token=token))
    solution = json.loads(subprocess.run([sys.executable, os.path.join(HERE, "db_tool.py"), "solution"],
                                         check=True, capture_output=True, text=True, env=db_env).stdout)
    status, data = call("POST", "/api/puzzle/daily/submit", {"grid": solution}, token=token)
    case(A, "correct answer", "accepted with a time", status == 200 and data["is_correct"] and data["elapsed_seconds"] > 0, data.get("message"))
    recorded = data.get("elapsed_seconds")
    status, data = call("POST", "/api/puzzle/daily/submit", {"grid": [0] * 81}, token=token)
    case(A, "submitting again after solving", "original time kept", data.get("elapsed_seconds") == recorded, data.get("message"))
    expect(A, "Start again after solving", 400, call("POST", "/api/puzzle/daily/start", token=token))

    A = "Practice"
    expect(A, "practice without logging in", 401, call("POST", "/api/practice/new"))
    status, data = call("POST", "/api/practice/new?difficulty=banana", token=token)
    case(A, "unknown difficulty", "falls back to medium", status == 200 and data["difficulty"] == "medium", f"{status} {data.get('difficulty')}")
    expect(A, "check a puzzle that does not exist", 404, call("POST", "/api/practice/999999/check", {"grid": [0] * 81}, token=token))
    rejected(A, "puzzle number that is not a number", call("POST", "/api/practice/abc/check", {"grid": [0] * 81}, token=token))
    rejected(A, "negative puzzle number", call("POST", "/api/practice/-1/check", {"grid": [0] * 81}, token=token))
    status, data = call("POST", f"/api/practice/{10**30}/check", {"grid": [0] * 81}, token=token)
    case(A, "absurdly large puzzle number", "rejected with a 4xx message", 400 <= status < 500, describe(status, data))

    A = "Many players at once"

    def play(number):
        name = f"load{number:02d}"
        statuses = [register(name)[0]]
        status, data = login(name)
        statuses.append(status)
        mine = data["access_token"]
        statuses.append(call("POST", "/api/puzzle/daily/start", token=mine)[0])
        statuses.append(call("POST", "/api/puzzle/daily/submit", {"grid": solution}, token=mine)[0])
        statuses.append(call("GET", "/api/leaderboard/daily")[0])
        statuses.append(call("GET", "/api/stats/me", token=mine)[0])
        return statuses

    began = time.time()
    with ThreadPoolExecutor(40) as pool:
        statuses = [s for run in pool.map(play, range(40)) for s in run]
    errors = sum(s >= 400 for s in statuses)
    case(A, "40 players sign up, solve and view boards together", "no failed requests", errors == 0,
         f"{len(statuses)} requests, {errors} failed, {time.time() - began:.1f}s")
    _, board = call("GET", "/api/leaderboard/daily")
    ranks = [row["rank"] for row in board]
    case(A, "leaderboard afterwards", "41 players ranked 1-41", ranks == list(range(1, 42)), f"{len(board)} rows")

    began = time.time()
    with ThreadPoolExecutor(10) as pool:
        practice = list(pool.map(lambda _: call("POST", "/api/practice/new?difficulty=hard", token=token)[0], range(10)))
    case(A, "10 hard practice puzzles requested together", "all generated", practice == [200] * 10,
         f"{practice.count(200)}/10 in {time.time() - began:.1f}s")
finally:
    server.terminate()
    server.wait(timeout=10)
    log.close()

crashes = open(log.name).read().count("Traceback")
print(f"\n{sum(results)} passed, {len(results) - sum(results)} failed, {len(results)} total. Server crash reports in log: {crashes}")
sys.exit(0 if all(results) and not crashes else 1)

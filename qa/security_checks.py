"""
Security and reliability checks against a real server on a throwaway database.
Each check says what should happen before it runs.

    cd backend && ./venv/bin/python ../qa/security_checks.py

Uses a temporary SQLite file unless SUDORANK_QA_DATABASE_URL is set (see db_tool.py).
Exits with an error if any check fails.
"""
import json, os, statistics, subprocess, sys, tempfile, time
import urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(HERE, "..", "backend")
ROOT = os.path.join(HERE, "..")
PORT = 8003
BASE = f"http://127.0.0.1:{PORT}"
sys.path.insert(0, HERE)
import db_tool  # noqa: E402

DB_URL = db_tool.database_url()
db_env = {**os.environ, "SUDORANK_QA_DATABASE_URL": DB_URL}
workdir = tempfile.mkdtemp()
results = []
running = []
import atexit
atexit.register(lambda: [process.terminate() for process in running if process.poll() is None])


def case(area, name, expected, passed, actual):
    results.append(passed)
    print(f"{'PASS' if passed else 'FAIL'} | {area} | {name} | expected: {expected} | actual: {actual}")


def start_server(extra_env=None, wait=True):
    try:
        urllib.request.urlopen(BASE + "/api/health", timeout=1)
        sys.exit(f"Something is already listening on {PORT}; not testing against it.")
    except OSError:
        pass
    subprocess.run([sys.executable, os.path.join(HERE, "db_tool.py"), "reset"], check=True, env=db_env)
    log = open(os.path.join(workdir, f"server-{time.time()}.log"), "w")
    env = {k: v for k, v in os.environ.items() if not k.startswith("SUDORANK_")}
    env.update({"SUDORANK_DATABASE_URL": DB_URL, "PYTHONDONTWRITEBYTECODE": "1", **(extra_env or {})})
    process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT)],
                               cwd=BACKEND, env=env, stdout=log, stderr=subprocess.STDOUT)
    process.log_path = log.name
    running.append(process)
    if wait:
        for _ in range(100):
            if process.poll() is not None:
                break
            try:
                urllib.request.urlopen(BASE + "/api/health", timeout=1)
                return process
            except OSError:
                time.sleep(0.1)
    return process


def stop(process):
    if process.poll() is None:
        process.terminate()
        process.wait(timeout=10)


def call(method, path, body=None, form=None, token=None, raw=None, headers=None):
    headers = dict(headers or {})
    data = None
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
            return response.status, json.loads(response.read() or "null"), response.headers
    except urllib.error.HTTPError as error:
        text = error.read().decode()
        try:
            return error.code, json.loads(text), error.headers
        except ValueError:
            return error.code, text, error.headers
    except OSError as error:
        return 0, str(error), {}


def register(name, password="correct-horse-1"):
    return call("POST", "/api/auth/register", {"username": name, "password": password})


def login(name, password):
    return call("POST", "/api/auth/login", form={"username": name, "password": password})


def bearer(name, password="correct-horse-1"):
    status, body, _ = login(name, password)
    assert status == 200, f"could not log in as {name}: {status} {body}"
    return body["access_token"]


# ---- 1. Guessing passwords ----
server = start_server()
register("victim"); register("bystander")
codes = [login("victim", f"wrong-guess-{i}")[0] for i in range(12)]
case("Password guessing", "12 wrong passwords for one account in a row",
     "the server starts refusing (429) after a handful", 429 in codes[:8], f"statuses {sorted(set(codes))}, first refusal at attempt {codes.index(429) + 1 if 429 in codes else 'never'}")
status, body, headers = login("victim", "correct-horse-1")
case("Password guessing", "the right password right after a burst of wrong ones",
     "refused too (429), otherwise guessing can simply continue", status == 429, f"status {status}")
case("Password guessing", "a refusal says how long to wait", "Retry-After header and a readable message",
     status == 429 and bool(headers.get("Retry-After")) and "try again" in str(body).lower(), f"Retry-After={headers.get('Retry-After')}, body={body}")
status, _, _ = login("bystander", "correct-horse-1")
case("Password guessing", "a different player logging in during the burst", "unaffected (200)", status == 200, f"status {status}")
status, _, _ = login("Victim", "correct-horse-1")
case("Password guessing", "the same account with different capitals", "still counted as the same account (429)", status == 429, f"status {status}")

# ---- 2. Does the login give away which names exist? ----
register("known_player")
for i in range(7):
    register(f"real_{i}")


def timed(name):
    started = time.perf_counter()
    login(name, "not-the-password")
    return time.perf_counter() - started


# One wrong try per name, because repeated tries at one name are (rightly) refused.
known = statistics.median(timed(f"real_{i}") for i in range(7))
unknown = statistics.median(timed(f"not_a_player_{i}") for i in range(7))
case("Name guessing", "wrong password for a real name vs. a name that does not exist",
     "about the same time, so timing does not reveal which names exist", abs(known - unknown) < 0.35 * max(known, unknown),
     f"real name {known * 1000:.0f} ms, unknown name {unknown * 1000:.0f} ms")

# ---- 3. Response headers ----
status, _, headers = call("GET", "/api/health")
status2, _, headers2 = call("GET", "/api/auth/me", token="not-a-token")
for header, wanted in [("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer")]:
    case("Browser protections", f"{header} on replies", wanted, headers.get(header) == wanted and headers2.get(header) == wanted, headers.get(header))
case("Browser protections", "personal data is not cached", "Cache-Control: no-store on API replies",
     "no-store" in (headers2.get("Cache-Control") or ""), headers2.get("Cache-Control"))

# ---- 4. Oversized requests ----
def send_huge_request(size=20_000_000):
    """Send a big request in pieces and read the answer, which the server may give before we finish."""
    import socket
    started = time.perf_counter()
    connection = socket.create_connection(("127.0.0.1", PORT), timeout=30)
    head = (f"POST /api/auth/register HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\n"
            f"Content-Length: {size}\r\n\r\n").encode()
    sent = 0
    try:
        connection.sendall(head)
        while sent < size:
            sent += connection.send(b"a" * min(65536, size - sent))
    except OSError:
        pass  # the server answered and hung up early, which is the point
    reply = b""
    try:
        reply = connection.recv(4096)
    except OSError:
        pass
    connection.close()
    status = int(reply.split(b" ")[1]) if reply.startswith(b"HTTP/") else 0
    return status, time.perf_counter() - started, sent


status, elapsed, sent_bytes = send_huge_request()
case("Oversized requests", "a 20 MB sign-up request", "refused as too large (413) without reading all of it", status == 413, f"status {status} in {elapsed:.1f}s, {sent_bytes // 1024} KB sent")
status, _, _ = register("still_works")
case("Oversized requests", "normal requests straight afterwards", "work (201)", status == 201, f"status {status}")

# ---- 5. Abuse of the puzzle generator ----
register("generator"); token = bearer("generator")
codes = [call("POST", "/api/practice/new?difficulty=hard", token=token)[0] for _ in range(45)]
case("Heavy requests", "45 hard practice puzzles in a few seconds from one player",
     "limited (429) so one player cannot use up the server or fill the database", 429 in codes, f"{codes.count(200)} created, {codes.count(429)} refused")

# ---- 6. What replies reveal ----
status, body, _ = call("GET", "/api/auth/me", token=bearer("known_player"))
case("Information leaks", "account details reply", "no password or hash in it", "hash" not in json.dumps(body).lower() and "password" not in json.dumps(body).lower(), json.dumps(body))
status, body, _ = call("GET", "/api/practice/abc/../../etc/passwd", token=token)
case("Information leaks", "nonsense address", "plain 404, no file paths or code", status == 404 and "/Users" not in str(body) and "Traceback" not in str(body), f"{status} {str(body)[:60]}")
status, body, _ = call("POST", "/api/auth/login", raw=b"{not json")
case("Information leaks", "broken request body", "a 4xx reply, no code or file paths", 400 <= status < 500 and "Traceback" not in str(body) and "/Users" not in str(body), f"{status} {str(body)[:60]}")
import jwt as forged  # PyJWT
status, _, _ = call("GET", "/api/auth/me", token=forged.encode({"sub": "known_player", "exp": 9999999999}, "dev-secret-change-me", algorithm="HS256"))
case("Login tokens", "token signed with the published development key and no password stamp", "rejected (401)", status == 401, f"status {status}")
stop(server)

# ---- 7. Safe settings when hosting ----
server = start_server({"SUDORANK_ENV": "production"}, wait=False)
time.sleep(4)
died = server.poll() is not None
log_text = open(server.log_path).read()
case("Hosting settings", "start in production mode with no secret key", "refuses to start and says why",
     died and "SUDORANK_SECRET_KEY" in log_text, "server stopped" if died else "server started anyway with the public development key")
stop(server)
server = start_server({"SUDORANK_ENV": "production", "SUDORANK_SECRET_KEY": "short"}, wait=False)
time.sleep(4)
case("Hosting settings", "production mode with a too-short key", "refuses to start", server.poll() is not None, "server stopped" if server.poll() is not None else "server started anyway")
stop(server)
server = start_server({"SUDORANK_ENV": "production", "SUDORANK_SECRET_KEY": "k" * 48})
case("Hosting settings", "production mode with a proper key", "starts normally", server.poll() is None, "running" if server.poll() is None else "stopped")
stop(server)

# ---- 8. Repository hygiene ----
tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
risky = [f for f in tracked if f.lower().endswith((".db", ".env", ".pem", ".key"))]
case("Repository", "database files, .env files or keys committed", "none", not risky, risky or "none")

print(f"\n{sum(results)} passed, {len(results) - sum(results)} failed, {len(results)} total.")
sys.exit(0 if all(results) else 1)

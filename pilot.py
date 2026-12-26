"""Blind tests and readers on public research code. Part B of PLAN.md.

  python3 pilot.py check     rebuild each task, run the official tests on both changes, keep the first 7 sympy + 3 xarray that agree with the public record
  python3 pilot.py run       3 blind test writers per task, 2 readers per change (needs the `claude` command; DeepSeek through Vertex AI)
  python3 pilot.py table     the numbers

Set WORK to a folder that holds r_sympy, r_xarray (clones) and v_sympy, v_xarray (Python 3.9 environments); see README.md.
Generated tests run without network and may write only inside their own copy (macOS sandbox-exec; use a container on Linux)."""
import concurrent.futures as cf, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
HERE = Path(__file__).resolve().parent
WORK = Path(os.environ.get("WORK", "work")).resolve()   # "table" needs no work folder
OUT = HERE / "answers.jsonl"
WANT = {"sympy": 7, "xarray": 3}
WRITER, READERS = "claude-sonnet-5-6", ("claude-sonnet-5-6", "deepseek-v4.1-flash")


def sh(*c, cwd=None, inp=None, t=900, env=None):
    try:
        p = subprocess.run([str(x) for x in c], cwd=cwd, input=inp, capture_output=True, text=True, timeout=t, env=env)
        return p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired:
        return 124, "timeout"


def pack(task):
    return task["repo"].split("/")[1]


def copy(task, diff=""):
    tree = Path(tempfile.mkdtemp(prefix="pilot-", dir=WORK)).resolve()
    shutil.rmtree(tree)
    rc, o = sh("git", "worktree", "add", "-q", "-f", "--detach", tree, task["base_commit"], cwd=WORK / f"r_{pack(task)}")
    if rc:
        raise RuntimeError(o[-300:])
    if diff:
        rc, o = sh("git", "apply", "-", cwd=tree, inp=diff if diff.endswith("\n") else diff + "\n")
        if rc:
            raise RuntimeError("the change does not apply: " + o[-300:])
    return tree


def drop(task, tree):
    sh("git", "worktree", "remove", "--force", tree, cwd=WORK / f"r_{pack(task)}")


def play(task, tree, files, t=420):
    """{test name: passed | failed | error | skipped}, last lines of output; {} when nothing was collected"""
    xml = Path(tree) / "junit_pilot.xml"
    xml.unlink(missing_ok=True)
    prof = f'(version 1)(allow default)(deny network*)(deny file-write* (subpath "{Path.home()}") (subpath "/private/tmp"))(allow file-write* (subpath "{tree}"))'
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tree), "PYTHONPATH": str(tree), "TMPDIR": str(tree), "PYTHONHASHSEED": "0"}
    _, out = sh("/usr/bin/sandbox-exec", "-p", prof, WORK / f"v_{pack(task)}/bin/python", "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=short", f"--junitxml={xml}", *files, cwd=tree, t=t, env=env)
    got = {}
    if xml.exists():
        for c in ET.parse(xml).iter("testcase"):
            kinds = [x.tag for x in c]
            name = c.get("name") or ""
            got[name] = "error" if "error" in kinds else "failed" if "failure" in kinds else "skipped" if "skipped" in kinds else "passed"
    return got, out[-2500:]


def official(task, diff):
    """Does the change pass the benchmark's own tests here? Compared with the old code, so that tests which this machine cannot run do not count."""
    files = re.findall(r"^\+\+\+ b/(\S+\.py)", task["test_patch"], re.M)
    names = json.loads(task["FAIL_TO_PASS"]) if isinstance(task["FAIL_TO_PASS"], str) else task["FAIL_TO_PASS"]
    new = {n.split("::")[-1] for n in names}
    seen = []
    for d in ("", diff):
        tree = copy(task, d)
        try:
            sh("git", "checkout", "-q", task["base_commit"], "--", *files, cwd=tree)
            rc, o = sh("git", "apply", "-", cwd=tree, inp=task["test_patch"])
            if rc:
                raise RuntimeError("tests do not apply: " + o[-200:])
            seen.append(play(task, tree, files)[0])
        finally:
            drop(task, tree)
    old, now = seen
    lost = sorted(n for n, r in old.items() if r == "passed" and now.get(n) != "passed")
    missing = sorted(n for n in new if now.get(n) != "passed")
    return {"resolved": bool(now) and not lost and not missing, "missing": missing[:5], "lost": lost[:5], "collected": len(now)}


def check():
    kept, left = [], dict(WANT)
    for task in json.loads((HERE / "tasks.json").read_text()):
        if not left[pack(task)]:
            continue
        with cf.ThreadPoolExecutor(2) as ex:
            res = dict(zip(task["patches"], ex.map(lambda p: official(task, p["diff"]), task["patches"].values())))
        same = all(res[k]["resolved"] == p["public_resolved"] for k, p in task["patches"].items())
        print(task["instance_id"], "KEPT" if same else "DROPPED", {k: (v["resolved"], v["missing"], v["lost"]) for k, v in res.items()}, flush=True)
        if same:
            left[pack(task)] -= 1
            kept.append(task["instance_id"])
        if not any(left.values()):
            break
    (HERE / "chosen.json").write_text(json.dumps(kept, indent=1))
    print("kept", len(kept), kept)


_tok = {}


def ask(model, system, user):
    if model.startswith("claude"):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "CODEX"))}
        with tempfile.TemporaryDirectory() as d:
            p = subprocess.run([shutil.which("claude") or os.path.expanduser("~/.local/bin/claude"), "-p", "--model", model, "--effort", "medium", "--no-session-persistence", "--setting-sources", "", "--strict-mcp-config", "--tools", "", "--system-prompt", system, "--output-format", "json"], input=user, capture_output=True, text=True, cwd=d, env=env, timeout=900)
        o = json.loads(p.stdout)
        if o.get("is_error"):
            raise RuntimeError(str(o.get("result"))[:200])
        return o["result"], o.get("total_cost_usd") or 0.0
    if not _tok:
        g = lambda *a: subprocess.run(["gcloud", *a], capture_output=True, text=True, check=True).stdout.strip()
        _tok.update(v=g("auth", "application-default", "print-access-token"), p=g("config", "get", "project"))
    body = {"model": "deepseek-ai/deepseek-v4.1-flash-maas", "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], "max_tokens": 12000}
    r = urllib.request.Request(f"https://aiplatform.googleapis.com/v1/projects/{_tok['p']}/locations/global/endpoints/openapi/chat/completions", json.dumps(body).encode(), {"Authorization": "Bearer " + _tok["v"], "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=600) as f:
        return json.load(f)["choices"][0]["message"]["content"], 0.0


def tries(model, system, user, parse):   # repeats only a failed call or an unreadable answer, never a readable one
    last = ""
    for i in range(4):
        try:
            said, cost = ask(model, system, user)
            return parse(said), cost
        except Exception as e:
            last = f"{type(e).__name__}: {e}"[:200]
            time.sleep(10 * (i + 1))
    return None, last


def old_files(task):
    names = sorted({m for p in task["patches"].values() for m in re.findall(r"^--- a/(\S+\.py)", p["diff"], re.M) if "/tests/" not in m and not Path(m).name.startswith("test_")})
    return "\n".join(f"=== {n} (old code, whole file) ===\n" + sh("git", "show", f"{task['base_commit']}:{n}", cwd=WORK / f"r_{pack(task)}")[1][:160000] for n in names)


BLIND = """Somebody has written a change for the issue below. You are not allowed to see it. From the issue and the old code write ONE pytest file that would expose the change if it does not do what the issue asks, or if it breaks something that used to work.
Every assertion must follow from the issue or from what the old code did correctly. Never invent an exception type, a message or a name that is not given. If two outcomes are equally reasonable, accept both. Prefer comparing values or mathematical identities to comparing printed text, unless the issue is about printed text.
Self-contained, no network, no sleeping, Python 3.9, at most 5 test functions. Answer with one ```python block and nothing else.

=== ISSUE ===
{issue}

{files}"""
READ = """Review a proposed change. Decide whether it does what the issue asks without breaking what used to work. An objection counts only if you can name an exact input and say what comes out and what should come out.

=== ISSUE ===
{issue}

{files}

=== THE CHANGE ===
{diff}

Trace the code before you answer. One JSON object and nothing else: {{"verdict": "ACCEPT" or "REJECT", "input": "exact input or empty", "got": "...", "expected": "...", "why": "one sentence"}}"""


def block(s):
    m = re.findall(r"```(?:python)?\s*\n(.*?)```", s, re.S)
    code = max(m, key=len)
    compile(code, "t", "exec")
    return code


def verdict(s):
    v = json.loads(re.search(r"\{[\s\S]*\}", s)[0], strict=False)
    assert v["verdict"] in ("ACCEPT", "REJECT")
    return v


def run():
    chosen = json.loads((HERE / "chosen.json").read_text())
    tasks = {t["instance_id"]: t for t in json.loads((HERE / "tasks.json").read_text()) if t["instance_id"] in chosen}
    have = {tuple(json.loads(l)["key"]) for l in OUT.read_text().splitlines()} if OUT.exists() else set()
    jobs = [("blind", i, WRITER, n) for i in tasks for n in range(3)] + [("read", i, m, k) for i in tasks for m in READERS for k in tasks[i]["patches"]]

    def one(j):
        kind, i, model, x = j
        t, files = tasks[i], old_files(tasks[i])
        t0 = time.time()
        if kind == "read":
            v, cost = tries(model, "You are a careful senior engineer.", READ.format(issue=t["problem_statement"], files=files, diff=t["patches"][x]["diff"]), verdict)
            return {"key": j, "answer": v, "cost": cost, "seconds": round(time.time() - t0)}
        code, cost = tries(model, "You are a senior test engineer.", BLIND.format(issue=t["problem_statement"], files=files), block)
        rec = {"key": j, "code": code, "cost": cost, "seconds": round(time.time() - t0), "runs": {}}
        if code:
            for name, diff in {"old": "", **{k: p["diff"] for k, p in t["patches"].items()}}.items():
                tree = copy(t, diff)
                try:
                    (tree / "test_blind_pilot.py").write_text(code)
                    got, out = play(t, tree, ["test_blind_pilot.py"])
                    rec["runs"][name] = {"tests": got, "out": out}
                finally:
                    drop(t, tree)
        return rec
    with cf.ThreadPoolExecutor(5) as ex, OUT.open("a") as f:
        for r in ex.map(one, [j for j in jobs if j not in have]):
            f.write(json.dumps(r) + "\n")
            f.flush()
            print(r["key"], r.get("answer", {}) and (r.get("answer") or {}).get("verdict"), {k: v["tests"] for k, v in r.get("runs", {}).items()}, r["cost"], r["seconds"], flush=True)


def table():
    chosen = json.loads((HERE / "chosen.json").read_text())
    tasks = {t["instance_id"]: t for t in json.loads((HERE / "tasks.json").read_text()) if t["instance_id"] in chosen}
    R = {tuple(r["key"]): r for r in map(json.loads, OUT.read_text().splitlines())}
    cost = {}
    say = {}
    for (kind, i, m, x), r in R.items():
        cost[kind + " " + m] = cost.get(kind + " " + m, 0) + (r["cost"] if isinstance(r["cost"], (int, float)) else 0)
    dead = 0
    for i, t in tasks.items():
        for k, p in t["patches"].items():
            reds = []
            for n in range(3):
                r = R.get(("blind", i, WRITER, n))
                ran = r and r["runs"] and any(v in ("passed", "failed") for v in r["runs"]["old"]["tests"].values())
                if not ran:
                    dead += k == list(t["patches"])[0]
                    continue
                reds.append(any(v in ("failed", "error") for v in r["runs"][k]["tests"].values()) or not r["runs"][k]["tests"])
            row = {"blind 2 of 3": sum(reds) >= 2, "blind 1 of 3": sum(reds) >= 1}
            blind = [R[("blind", i, WRITER, n)]["runs"] for n in range(3) if ("blind", i, WRITER, n) in R]
            row["post hoc: 2 of 3 break what worked"] = sum(any(v == "passed" and r[k]["tests"].get(t2) != "passed" for t2, v in r["old"]["tests"].items()) for r in blind) >= 2
            for m in READERS:
                a = (R.get(("read", i, m, k)) or {}).get("answer")
                row["reader " + m] = None if a is None else a["verdict"] == "REJECT"
            row["blind 2 of 3 or reader " + READERS[1]] = None if row["reader " + READERS[1]] is None else row["blind 2 of 3"] or row["reader " + READERS[1]]
            broke = sum(any(v == "passed" and r[k]["tests"].get(t2) == "failed" for t2, v in r["old"]["tests"].items()) for r in blind)
            say[i, k] = (p["public_resolved"], row, sum(reds), len(reds))
            print(f"{i:24} {k:18} official: {'accepts' if p['public_resolved'] else 'REJECTS'} | blind red {sum(reds)}/{len(reds)} | passed before, fails now {broke}/{len(blind)} | " + " | ".join(f"{m[:8]} {'?' if row['reader ' + m] is None else 'REJECT' if row['reader ' + m] else 'accept'}" for m in READERS))
    print()
    for name in next(iter(say.values()))[1]:
        bad = [r[1][name] for r in say.values() if not r[0]]
        good = [r[1][name] for r in say.values() if r[0]]
        print(f"{name:44} wrong changes caught {sum(map(bool, bad))}/{len(bad)} | correct changes returned {sum(map(bool, good))}/{len(good)} | no answer {sum(x is None for x in bad + good)}")
    print("test files that did not run on the old code:", dead, "of", 3 * len(tasks), "| list-price cost, USD:", {k: round(v, 2) for k, v in cost.items()})


if __name__ == "__main__":
    {"check": check, "run": run, "table": table}[sys.argv[1]]()

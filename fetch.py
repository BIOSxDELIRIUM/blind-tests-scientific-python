"""Public inputs for part B: python3 fetch.py -> tasks.json (candidates in the order of PLAN.md)."""
import concurrent.futures as cf, json, random, re, urllib.request, urllib.parse
from pathlib import Path
HERE = Path(__file__).resolve().parent
SUBS = {"gemini-3-pro-high": "20260226_mini-v2.0.0_gemini-3-pro-high", "gpt-5-2-high": "20260217_mini-v2.0.0_gpt-5-2-high"}


def get(url):
    with urllib.request.urlopen(url, timeout=90) as r:
        return r.read().decode()


rows = {}
for off in range(0, 500, 100):
    q = "https://datasets-server.huggingface.co/rows?dataset=princeton-nlp%2FSWE-bench_Verified&config=default&split=test&offset=" + str(off) + "&length=100"
    for r in json.loads(get(q))["rows"]:
        rows[r["row"]["instance_id"]] = r["row"]
print("tasks in the benchmark:", len(rows))
ours = sorted(i for i, r in rows.items() if r["repo"] in ("sympy/sympy", "pydata/xarray"))


def report(job):   # per_instance_details.json marks every task of one submission as unresolved, so read each report
    k, i = job
    try:
        return job, json.loads(get(f"https://swe-bench-submissions.s3.amazonaws.com/bash-only/{SUBS[k]}/logs/{i}/report.json"))
    except Exception:
        return job, None


done = {k: {} for k in SUBS}
with cf.ThreadPoolExecutor(12) as ex:
    for (k, i), rep in ex.map(report, [(k, i) for k in SUBS for i in ours]):
        if rep is not None:
            done[k][i] = {"resolved": bool(rep.get("resolved", rep.get(i, {}).get("resolved")))}
print("reports:", {k: (len(v), sum(x["resolved"] for x in v.values())) for k, v in done.items()})
pick = [i for i in ours if all(i in d for d in done.values()) and len({d[i]["resolved"] for d in done.values()}) == 2]
random.Random(20261223).shuffle(pick)
print("exactly one resolved:", len(pick), {p: sum(p in i for i in pick) for p in ("sympy", "xarray")})
out = []
for i in pick:
    patches = {}
    for k, v in SUBS.items():
        base = "https://swe-bench-submissions.s3.amazonaws.com/"
        keys = re.findall(r"<Key>([^<]+)", get(base + "?list-type=2&prefix=" + urllib.parse.quote(f"bash-only/{v}/logs/{i}/")))
        key = [x for x in keys if x.endswith("patch.diff")]
        patches[k] = {"diff": get(base + urllib.parse.quote(key[0])) if key else "", "public_resolved": bool(done[k][i]["resolved"])}
    r = rows[i]
    if all(p["diff"].strip() for p in patches.values()):
        out.append({k: r[k] for k in ("instance_id", "repo", "base_commit", "version", "problem_statement", "test_patch", "FAIL_TO_PASS", "PASS_TO_PASS")} | {"patches": patches})
    else:
        print("no patch file:", i)
(HERE / "tasks.json").write_text(json.dumps(out, indent=1))
print([(o["instance_id"], o["version"], {k: (len(p["diff"]), p["public_resolved"]) for k, p in o["patches"].items()}) for o in out])

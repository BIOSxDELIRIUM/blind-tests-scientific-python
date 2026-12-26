# Blind tests on research code: a first look

18 changes that AI agents wrote for 9 reported bugs in sympy and xarray, 9 accepted and 9 rejected by the official SWE-bench Verified tests. Can a reader, or a writer of tests who has not seen the change, tell them apart? Plan, with its amendments: PLAN.md. Raw answers and generated tests: answers.jsonl. Measured on 23 December 2026 by AI agents; no person has checked it line by line.

| Method | Rejected changes caught | Accepted changes returned |
|---|---|---|
| Three blind tests, two must fail (main rule, fixed in advance) | 5 of 9 | 4 of 9 |
| Three blind tests, one is enough | 6 of 9 | 5 of 9 |
| Claude Sonnet 5.6 reads the change | 8 of 9 | 7 of 9 |
| DeepSeek V4.1 Flash reads the change | 6 of 9 | 5 of 9 |
| In two of three blind files a test passed on the old code and fails on the changed code (rule chosen after the results) | 1 of 9 | 2 of 9 |
| Main rule or the DeepSeek reader (also printed by `pilot.py table`; not in the plan) | 6 of 9 | 7 of 9 |

18 changes from 9 bugs cannot rank the methods. None of them separates the two groups well.

Of the 4 accepted changes that blind tests returned, 2 break something that worked. `cases.py` shows it by running both versions:

- xarray-6461, change by Gemini 3 Pro: the time axis loses its own units and gets the units of the data (degK instead of hours). The project's own fix of April 2022 (pull request 6461) had the same defect; a user reported it in October 2022 (issue 7220) and it was repaired in November (pull request 7229). All of this is public and older than the models, so memory may have helped the test writers.
- xarray-4687, change by GPT-5.2: `xr.where(cond, x, 0)` returns its dimensions in another order than before.

The other two (sympy-13974, sympy-13091) turn on how much the issue asks for. Nobody has settled them.

The rule chosen after the results also caught one rejected change, xarray-4687 by Gemini 3 Pro, with the same reversed dimensions. `cases.py` runs that one too. `pilot.py table` shows for each change in how many blind files a test passed before and fails now: three of three for these three changes, none for the other fifteen. Running both versions shows that something which worked had changed in all three.

Sources for the xarray story: https://github.com/pydata/xarray/pull/6461, https://github.com/pydata/xarray/issues/7220, https://github.com/pydata/xarray/pull/7229.

## Limits of this run

Two AI models from other companies (DeepSeek V4.1 Flash and Gemini 4 Neon) read the code and named places that could move the numbers. We checked each against `answers.jsonl`; the counts below come from that file, not from `pilot.py table`.

- One does limit the run: `sympy/polys/polytools.py` (183 thousand characters, task sympy-18698) was cut at 160 thousand, so for that task the models did not see the end of the file, although the prompt called it whole.
- A call that failed or came back without a readable answer was made again, up to four calls in all. The unreadable answers were not kept and not counted. No writer and no reader ever saw a test result.
- The labels "accepted" and "rejected" come straight from the public record. `pilot.py check` matches official tests by name only, so a name clash could change which tasks were kept, but not a label.
- The rest changed nothing here: in the 27 generated test files no run ended in a collection error, no test name repeats, and every "passed before, fails now" is a real failure, not a skipped test. Every reader gave an answer.
- Nine bugs in two packages, and memory of old bugs, limit it far more than any of this.

## Run it again

macOS (sandbox-exec), git, uv, the `claude` command and, for the second reader, a Google Cloud project with DeepSeek on Vertex AI. The answers are saved, so `table` and `cases.py` need no model.

    export WORK=~/pilot_work; mkdir -p $WORK
    git clone --filter=blob:none https://github.com/sympy/sympy.git $WORK/r_sympy
    git clone --filter=blob:none https://github.com/pydata/xarray.git $WORK/r_xarray
    uv venv -p 3.9 $WORK/v_sympy; uv pip install -p $WORK/v_sympy/bin/python mpmath==1.3.0 'pytest<8'
    uv venv -p 3.9 $WORK/v_xarray; uv pip install -p $WORK/v_xarray/bin/python numpy==1.23.5 pandas==1.4.4 'pytest<8' scipy dask 'packaging<22' 'setuptools<60' bottleneck
    python3 pilot.py table; python3 cases.py                           # the numbers and the regressions, no model calls
    rm answers.jsonl; python3 fetch.py; python3 pilot.py check; python3 pilot.py run     # everything again (saved answers are skipped, so remove them first); the first run cost about 10 USD at list prices for Claude; DeepSeek and discarded repeats are not counted

Code: MIT. Text and answers: CC BY 4.0. Issues and changes quoted in tasks.json come from sympy (BSD), xarray (Apache 2.0) and the public SWE-bench submissions and keep their own terms.

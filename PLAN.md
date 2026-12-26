# Plan of two small measurements

Written before the first model call. Later changes go under "Amendments", never into the text above them.

(Part A of the plan was one case from our own private code. It is left out here: it cannot be repeated outside, and nothing in part B depends on it.)

## B. First look at research code

- Source: SWE-bench Verified, packages sympy and xarray only (pure Python, installable here). Two public submissions of mini-SWE-agent v2.0.0: Gemini 3 Pro (high) and GPT-5.2 (high).
- Choice of tasks: those where exactly one of the two submissions is marked resolved; shuffled with seed 20261223; the first 6 from sympy and the first 4 from xarray whose official tests give the same verdict on this machine as in the public record. If xarray gives fewer, sympy fills the gap. 10 tasks, 20 changes: 10 that the official tests accept and 10 that they reject.
- The balance of 10 and 10 is our choice. It says nothing about how often agents are wrong.
- Blind tests: 3 x claude-sonnet-5-6 per task, one attempt, no retry. They see the issue and the whole old text of the source files that either change touches (so the location leaks, the change does not). Main rule: a change is returned if in at least 2 of the 3 test files a test fails on it. Second rule: in at least 1 of 3. A file that cannot be collected on the old code is counted as "did not run".
- Readers: claude-sonnet-5-6 and deepseek-v4.1-flash, once per change. They see the issue, the same old files and the diff, and answer ACCEPT or REJECT with an exact input.
- Reported: wrong changes caught out of 10, correct changes returned out of 10, for each method; test files that did not run; cost.
- "Wrong" here means "rejected by the official tests". Those tests are known to reject some correct solutions. Every disagreement is listed; nobody relabels anything in this run.
- 20 changes cannot rank the methods. The question is only whether the prototype runs on research code at all, and what goes wrong.
- The tasks and their fixes are public and older than the models, so memory may help every method.

## Amendments

1. 23 December, 05:50, before any model call. The summary file of one public submission (per_instance_details.json) marks every task as unresolved, which is false. Verdicts are read from the report.json of each task instead. The rule for choosing tasks is unchanged.
2. 23 December, 06:37, before the calls for the last six tasks. Only 27 tasks had exactly one resolved submission, 11 of them had no patch file, and 7 of the remaining 16 gave another verdict on this machine than in the public record. The pool ended at 9 tasks (6 sympy, 3 xarray), 18 changes: 9 accepted and 9 rejected by the official tests. The first three tasks were run at 06:12 while the others were still being checked.
3. 23 December, 06:45, after the results. Added to the table: a row that counts only tests which passed on the old code and fail on the changed code. This rule was chosen after seeing the answers. cases.py was also written after the results: it runs two of the disagreements directly.
4. 23 December, after two outside AI readers (DeepSeek V4.1 Flash, Gemini 4 Neon) went through the code. Four things differ from the plan above. Source files were cut at 160 thousand characters; one file was longer (sympy-18698). A call that failed or gave no readable answer was made again, up to four calls in all. The code asks for 7 sympy and 3 xarray tasks instead of 6 and 4; the pool held 6 and 3, so the choice is the same. cases.py runs three changes, not two. Printing was added to pilot.py after the run (how many blind files passed before and fail now, for each change); no number moved.

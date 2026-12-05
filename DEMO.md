# DEMO - real runs, real numbers

Everything below was executed with the shipped `devpowers.py` while
building this release. Outputs are quoted from the actual runs.

## 1. A passing session (tier M)

The frozen example task (see `examples/measurement-spec.md`) was
worked in `examples/session-pass/`: a plan with two tasks, both
executed through the runner, a final review, then the gate.

```bash
$ python3 devpowers.py plan new --tier M --name textstat-demo
$ python3 devpowers.py plan add --id T1 --title "Counting functions with tests" \
    --files textstat.py,test_textstat.py --verify "python3 test_textstat.py"
$ python3 devpowers.py plan add --id T2 --title "CLI entry point and usage doc" \
    --files textstat.py,USAGE.md --verify "python3 textstat.py sample.txt"
$ python3 devpowers.py session start
session started: 20261205T070900Z-417a8b (tier M)
$ python3 devpowers.py session run --task T1 -- python3 test_textstat.py
ran: python3 test_textstat.py -> exit 0 (0.408s) [seq 2]
$ python3 devpowers.py session run --task T2 -- python3 textstat.py sample.txt
ran: python3 textstat.py sample.txt -> exit 0 (0.120s) [seq 3]
$ python3 devpowers.py session note --review T2 --file reviews/T2.md
review recorded for T2 [seq 4]
$ python3 devpowers.py session end
$ python3 devpowers.py check
verdict: PASS  (id V-417a8b-60220720)
tier: declared M | floor S | changed files 0 | lines changed 0
hash chain: OK
```

Exit code 0. The full artifacts - plan, journal, review, verdict -
are committed under `examples/session-pass/`; re-run `check` there
and it still passes, because the evidence is fingerprint-based, not
timestamp-based.

## 2. A claim without evidence (caught)

In `examples/session-fail/` the agent wrote "Ran the tests by hand,
everything passes, work is done" as a manual note and ended the
session. Manual notes never count as evidence:

```bash
$ python3 devpowers.py check
verdict: FAIL  (id V-6f6b8a-9eb5b8eb)
tier: declared S | floor S | changed files 0 | lines changed 0
hash chain: OK
  FAIL  task T1: no fresh successful runner evidence (no run recorded)
```

Exit code 2.

## 3. Stale evidence (caught)

A test run was recorded, then the source file was edited afterwards:

```bash
$ python3 devpowers.py check
verdict: FAIL  (id V-b1b364-6a7c2fc1)
tier: declared S | floor S | changed files 1 | lines changed 0
hash chain: OK
  FAIL  task T1: stale evidence - files changed after the recorded run: a.py
```

Exit code 2. The run was real; it just no longer proves the current
code. Re-running the test is the only fix.

## 4. Tier floor (caught)

A session declared tier S, but six plan files changed during it:

```bash
$ python3 devpowers.py check
verdict: FAIL  (id V-0cbf0d-63aa5ba8)
tier: declared S | floor M | changed files 6 | lines changed 0
hash chain: OK
  FAIL  tier floor violated: declared S but changes require M (6 files, 0 lines changed)
```

Exit code 2. Under-declaring the tier to skip the workflow does not
survive the gate.

## 5. Token-economy measurement (PROXY)

Method: the frozen proxy from `examples/measurement-spec.md` - total
SKILL.md word count loaded on the tier-M path, counted identically
(`len(text.split())`) on both sides. **This is a proxy for context
bulk, not a token bill.**

| superpowers path | words | devpowers path | words |
|---|---:|---|---:|
| using-superpowers | 492 | using-devpowers | 281 |
| brainstorming | 2,658 | clarify-first | 307 |
| writing-plans | 1,639 | plan-to-tasks | 319 |
| executing-plans | 2,985 | build-with-review | 347 |
| test-driven-development | 1,475 | test-pragmatic | 304 |
| requesting-code-review | 425 | prove-before-done | 300 |
| verification-before-completion | 580 | honest-report | 310 |
| **Total** | **10,254** | **Total** | **2,168** |

**devpowers loads 78.9% fewer words on the tier-M path by this
proxy** - past the internal >= 25% target. Superpowers numbers were
measured on a shallow clone of obra/superpowers (main, 5 Dec 2026);
its skills also pull in reference files on some paths, which this
proxy does not count on either side.

## 6. Conformance suite

```bash
$ python3 devpowers.py selftest
selftest: 14/14 passed
```

The suite covers: a complete journal passing; manual claims, stale
evidence, a tampered hash chain, a missing tier-L review, a tier
floor violation, and an unapproved external-risk task all failing;
an open session reporting INCOMPLETE (exit 3); corrupt plan/journal
files reported without a traceback; lint catching an overlong skill
and a broken frontmatter; and `init` installing both harnesses
idempotently.

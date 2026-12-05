<div align="center">

<img src="assets/logo.png" alt="devpowers logo" width="180">

# devpowers

**The agent workflow that has to prove it worked.**

Tiered S/M/L methodology for coding agents, with a deterministic evidence gate - claims are checked against tool-recorded proof, not trusted.

[![version](https://img.shields.io/badge/version-1.0.0-2563eb)](https://github.com/jawaadalah/devpowers/releases)
[![python](https://img.shields.io/badge/python-3.8%2B-2563eb)](https://www.python.org)
[![dependencies](https://img.shields.io/badge/dependencies-0-2563eb)](devpowers.py)
[![license](https://img.shields.io/badge/license-Apache--2.0-2563eb)](LICENSE)
[![selftest](https://img.shields.io/badge/selftest-14%2F14-2563eb)](selftest.py)

</div>

## Why

Agent skill packs like superpowers give coding agents a methodology -
but the methodology is text, and text can be skipped, faked, or
quietly outgrown. The agent says "tests pass, done", and nothing
anywhere checks whether a test actually ran, whether the code changed
after it ran, or whether the "small task" quietly touched six files.

devpowers keeps the methodology and adds the missing half: **a
deterministic checker**. Every execution that counts as evidence is
run and recorded by the tool itself, in a hash-chained session
journal. Before an agent may claim completion, `devpowers.py check`
verifies the record - freshness, ordering, reviews, tier floor,
human approvals - and issues a verdict the final report must quote.

## The three differences

1. **Tiered workflow (S/M/L).** Ceremony scales with the task. A
   two-file fix does not pay for a design document; a new project
   gets the full treatment. The checker enforces a floor from the
   actual change size, so under-declaring the tier fails the gate.
   Risk is a separate axis: publish/delete/send/pay tasks always
   need a recorded human approval, whatever their size.
2. **An evidence gate, not a promise.** Runner-recorded runs only -
   manual notes never count. Fingerprints make stale evidence
   detectable. A hash chain makes journal edits detectable. Verdicts:
   PASS (exit 0), FAIL (exit 2), INCOMPLETE (exit 3).
3. **Measured token economy.** Hard word caps on every skill,
   enforced by lint and the conformance suite, and a published proxy
   measurement: 2,168 words loaded on the tier-M path vs 10,254 for
   the equivalent superpowers path - 78.9% lighter by that proxy
   (method and caveats in [DEMO.md](DEMO.md)).

## Quickstart

```bash
# 1. Install the skills into your project (Claude Code + generic)
python3 devpowers.py init --dir /path/to/project

# 2. Plan and work, recording evidence through the runner
cd /path/to/project
python3 devpowers.py plan new --tier M
python3 devpowers.py plan add --id T1 --title "Add parser" \
    --files src/parser.py,tests/test_parser.py
python3 devpowers.py session start
python3 devpowers.py session run --task T1 -- python3 -m pytest tests/

# 3. Close the session and pass the gate before claiming done
python3 devpowers.py session end
python3 devpowers.py check        # PASS / FAIL / INCOMPLETE
```

## What's inside

- `skills/` - 10 skills: using-devpowers (bootstrap), clarify-first,
  plan-to-tasks, build-with-review, prove-before-done,
  test-pragmatic, debug-systematically, proof-gate, honest-report,
  writing-skills.
- `devpowers.py` - the tool: `init`, `plan`, `session`, `check`,
  `stats`, `doctor`, `lint`, `selftest`. Pure Python standard
  library, zero dependencies, no network, no telemetry.
- `examples/` - a complete passing session, a caught false claim,
  and the frozen measurement spec.
- `DEMO.md` - real runs with real outputs and numbers.

## Honest comparison

| | superpowers | devpowers |
|---|---|---|
| Stars / maturity | ~333k, the category leader | new, v1.0.0 |
| Harness support | 17 harnesses | 2 (Claude Code + generic) |
| Workflow weight | one full process for everything | tiered S/M/L |
| Compliance | instructions the agent should follow | instructions + a deterministic checker |
| Evidence | agent's word | tool-recorded runs, fingerprints, hash chain |
| Skill bulk (tier-M path proxy) | 10,254 words | 2,168 words |
| Reviews | requested | requested + structurally verified |
| Best for | teams running a full SDLC | solo developers who want proof without the process tax |

Superpowers is bigger, broader, and battle-tested. devpowers is for
the narrower job of making a solo agent's claims checkable.

## The gate's honest limits

The gate makes false claims **detectable, not impossible**. It
verifies records the tool itself wrote: a runner entry proves the
command ran, with that exit code, over files with those
fingerprints. It cannot judge whether a test was meaningful, whether
a review was thoughtful (it checks structure, existence, and order),
or stop an agent that simply never runs the gate - which is why the
final report must quote the verdict id, and why a missing verdict is
itself the tell. Treat PASS as "the record is consistent and
complete", not as a guarantee the work is good.

## License

Apache-2.0. See [LICENSE](LICENSE).

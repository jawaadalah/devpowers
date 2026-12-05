---
name: build-with-review
description: Use when executing a plan - builds task by task with evidence recorded by the tool runner, and reviews whose structure the gate can verify.
---

# Build with review

Execute the plan one task at a time. Every claim you will later make
about this work must trace to a record the tool wrote, so run real
commands through the runner - never from memory, never by assertion.

## Working a task

```bash
python3 devpowers.py session start
python3 devpowers.py session run --task T1 -- python3 -m pytest tests/
```

`session run` executes the command itself and records the command,
exit code, time, and fingerprints of the plan's files. A test you ran
outside the runner does not exist as far as the gate is concerned.
If a run fails, fix and re-run; the gate reads the last run.

Execution style by tier:

- **S/M inline**: work in this session, task by task.
- **L subagents**: one fresh subagent per task where the harness
  supports it, each given the task text and the plan, each reporting
  back before the next starts.

## Reviews

Reviews are files, not vibes. Write the review to `reviews/<task>.md`
with this structure:

- a heading naming the task id,
- what was checked, against the plan and the diff,
- findings by severity,
- a final line: `VERDICT: PASS` or `VERDICT: ISSUES`.

The file must exceed 200 bytes - a one-line review is not a review.
Record it: `python3 devpowers.py session note --review T1 --file reviews/T1.md`.

- **Tier L**: review every task after its last run, in two passes -
  first spec compliance (does it do what the plan said?), then code
  quality (is it built well?).
- **Tier M**: one final review after the last task's last run,
  covering the whole change.
- **Tier S**: no review file; the passing run is the evidence.

Issues found are fixed and re-run before moving on. A review that
reports ISSUES and is never followed by a fresh run fails the spirit
of the gate even where it passes its letter.

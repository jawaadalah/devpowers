---
name: plan-to-tasks
description: Use when a tier M or L task is understood and needs a plan - breaks work into small verifiable tasks recorded through the devpowers tool, never as hand-written files.
---

# Plan to tasks

A plan is a contract between you and the evidence gate. It is stored
as `plan.json` and managed only through the tool, so the checker can
read it exactly. Never hand-write or hand-edit `plan.json`.

## Create and fill the plan

```bash
python3 devpowers.py plan new --tier M [--new-project]
python3 devpowers.py plan add --id T1 --title "Parse config file" \
    --files src/config.py,tests/test_config.py \
    --verify "python3 -m pytest tests/test_config.py"
python3 devpowers.py plan render   # human-readable plan.md
```

## Sizing rules

- One task = 2-5 minutes of focused work, one clear outcome.
- Every task names the exact files it will touch. The checker uses
  this list for staleness and floor statistics, so guess honestly;
  a file you touch but did not declare is a plan defect.
- Every task carries a verify command or a concrete check. A task
  that cannot be verified cannot be proven - split it or rethink it.
- Order tasks so each leaves the project working. Dependencies first.

## Risk flag

Add `--risk external` to any task that publishes, deletes, sends to
third parties, or spends money. External tasks require a recorded
human approval (`session approve`) before their first run, and they
raise the session floor to tier M regardless of size.

## Tier notes

- **S**: no plan file. State the single step in your report instead.
- **M**: a short plan, typically 2-6 tasks.
- **L**: a full plan from the approved design document, including
  setup and finishing tasks (tests, docs, packaging) as real tasks,
  not afterthoughts.

If the work outgrows the plan mid-session, stop and add tasks through
the tool. A plan that quietly diverges from reality produces evidence
for the wrong work.

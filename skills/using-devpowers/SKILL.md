---
name: using-devpowers
description: Use when a coding session starts or a build/change request arrives - the devpowers bootstrap that classifies the task tier and routes to the right workflow skills.
---

# Using devpowers

You have a workflow system. It exists to make your claims checkable, not
to slow you down. Follow it whenever you build or change code.

## Priority and opt-out

1. The user's explicit instructions and the project's own rules
   (AGENTS.md, CLAUDE.md, repo conventions) always outrank devpowers.
2. If the user says "without devpowers" or `DEVPOWERS_OFF=1` is set,
   skip the whole workflow for this session. No argument, no trace.
3. Activate only on build/change intent in a code context. Questions,
   research, and reading code do not trigger any workflow.

## Classify the tier first

- **S** - small fix, 1-2 files, obvious change. Work, then prove.
- **M** - a feature inside one repo. Brief questions, a plan, one
  final review, then prove.
- **L** - new project or multi-repo work. Design document, detailed
  plan, per-task reviews, then prove.

Any task that publishes, deletes, sends, or pays is at least **M** and
needs a recorded human approval before it runs, whatever its size.
Propose the tier in one line. The checker enforces a floor from the
actual change size, so under-classifying will fail the gate later.

## The loop

clarify-first -> plan-to-tasks -> build-with-review ->
prove-before-done. Supporting skills (test-pragmatic,
debug-systematically, proof-gate) load only when their stage is
active. Report with honest-report.

## The one hard rule

Never say "done" without a verdict. Evidence is recorded by the tool
(`devpowers.py session run`), never by your say-so. Run the gate,
quote its verdict id, and let the record speak.

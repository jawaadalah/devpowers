---
name: debug-systematically
description: Use when something is broken, failing, or behaving unexpectedly - a four-phase root-cause process that forbids guessing and repeated blind retries.
---

# Debug systematically

Random fixes burn time and hide causes. Work the four phases in
order; each phase produces evidence the next one uses.

## Phase 1 - Reproduce

Get the failure to happen on demand: the exact command, input, and
output. Run it through the runner so the failing record exists.
A bug you cannot reproduce is a bug you cannot prove fixed.
Note what the failure is *not*: which inputs pass, which versions
work, when it started.

## Phase 2 - Isolate

Shrink the failing case. Binary-search the input, the config, the
recent changes. Read the actual error and the actual code path -
not the code path you remember. Form the boundary: "fails when X,
passes when not-X."

## Phase 3 - Hypothesize

State one hypothesis in one sentence: "The parser drops the second
record because the delimiter is consumed twice." Design the smallest
check that would prove it wrong. Run that check, not a fix. If the
hypothesis dies, write the next one. Three dead hypotheses in a row
means your model of the system is wrong - go back to Phase 2 and
gather more boundary evidence instead of guessing harder.

## Phase 4 - Fix and lock

Fix the cause at the boundary you found, not the symptom at the
surface. Then:

1. Add a regression test that fails without the fix.
2. Run the failing reproduction from Phase 1 - it must pass now.
3. Run the surrounding suite; record all of it through the runner.

Report the root cause in one sentence in your final summary. "Fixed
the bug" without a cause means Phase 3 never happened.

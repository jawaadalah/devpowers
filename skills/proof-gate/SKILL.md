---
name: proof-gate
description: Use when about to start expensive, long, or hard-to-reverse work - run the cheapest check that can catch the dominant failure before committing to the full job.
---

# Proof gate

Expensive work deserves a cheap gate in front of it. Before a long
build, a full test suite, a big render, a bulk operation, or a long
background job, ask: what failure would waste the most time here,
and what is the cheapest check that catches it?

## The pattern

1. **Name the dominant failure.** Not all failures - the one that
   history says actually happens: wrong input shape, missing file,
   bad ordering, a silent crash in the first minute, a wrong target.
2. **Build the smallest proof.** One file instead of the batch, one
   frame instead of the render, the first minute of the log instead
   of the whole run, a syntax/AST parse instead of the execution.
3. **Run the proof and look at it yourself.** A proof you did not
   inspect is a ritual, not a gate.
4. **Only then commit to the full job.**

## Standing examples

- After restructuring a file, parse it and check definition order
  before launching the long run that depends on it.
- After starting any background job, check its first log lines for
  real progress and the absence of a traceback. "It started" is not
  "it is working."
- Before a bulk edit, apply it to one target and diff the result.
- Before claiming a generator works, run it on the smallest input
  and examine the actual output, not the exit code. Exit 0 is not
  success; the expected output artifact, freshly stamped, is.

## When to skip

Truly trivial, instantly reversible actions need no gate. The gate
exists for work whose failure costs more than the proof does - which
is most non-trivial work. When in doubt, the proof is usually
cheaper than you think and the failure more expensive.

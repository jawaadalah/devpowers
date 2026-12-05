---
name: prove-before-done
description: Use when work looks finished and you are about to claim completion - runs the deterministic evidence gate and forbids done-claims the record cannot support.
---

# Prove before done

"Looks finished" is not finished. Before any completion claim, run
the gate and let it judge the record:

```bash
python3 devpowers.py session end
python3 devpowers.py check
```

## Reading the verdict

- **PASS (exit 0)** - every task has fresh, runner-recorded evidence,
  required reviews exist, the tier floor held, the hash chain is
  intact. You may claim completion.
- **FAIL (exit 2)** - a rule was violated: stale evidence, a broken
  chain, a missing approval, an under-declared tier. Fix the cause
  (usually: actually run the thing, or record the approval) and
  check again. Never argue with the gate in your report; either the
  record satisfies it or it does not.
- **INCOMPLETE (exit 3)** - work is still open: no `session end` yet,
  or tasks lack evidence without a violation. This is a status, not
  a success. Report it as unfinished.

## Freshness is the usual trap

Evidence goes stale when a file changes after its recorded run. If
you edited anything after the last test run - even a comment - the
evidence for that task no longer proves the current code. Re-run.

## Quoting the verdict

Your final report must quote the verdict id from
`.devpowers/verdict.json` (for example `V-c7910c-9f3ab21c`) next to
the verdict word. A completion claim without a verdict id is an
unproven claim, and honest-report forbids it.

The gate makes false claims detectable, not impossible. Do not
manufacture journal entries, do not edit journals by hand (the chain
will show it), and do not shop for a passing session by starting a
fresh one over failed work - report the failure instead.

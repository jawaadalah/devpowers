---
name: test-pragmatic
description: Use when implementing or changing behavior - proportional testing: tests first for logic and regressions, cheap proof first for presentation and configuration changes.
---

# Test pragmatic

Testing effort should match failure cost. Write tests first where
tests are strong, and use cheaper proof where tests are weak. Never
skip verification entirely - that is the only real sin here.

## Tests first (the default for logic)

For new behavior, parsing, calculation, state changes, and anything
with a history of breaking:

1. Write the failing test. Run it through the runner and watch it
   fail for the right reason.
2. Write the smallest code that passes.
3. Re-run through the runner; the recorded green run is your
   evidence.

```bash
python3 devpowers.py session run --task T2 -- python3 -m pytest tests/test_config.py
```

Deleting working code merely because no test preceded it is waste,
not rigor. If you wrote code first, write the test now, run it, and
let the record show a green suite over the final code.

## Cheap proof first (presentation and configuration)

For layout, styling, config values, and generated artifacts, a unit
test often proves little. Use the cheapest check that can catch the
dominant failure: render and look, parse the file, run the linter,
diff the output. Escalate to the expensive full check only after the
cheap one passes (see proof-gate).

## Regression rule

Every bug fix ships with a test that fails on the old code and
passes on the new - or a written note in the review file explaining
why that was impossible here. "Fixed it, trust me" is not a fix.

## What counts

Only runs recorded by `session run` count as evidence. Keep test
commands short, deterministic, and free of network access where
possible; a flaky suite trains everyone to ignore red.

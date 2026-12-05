# Frozen measurement spec (concept section 9)

This spec is frozen. It defines the example task and the proxy method
used for the token-economy measurement reported in `DEMO.md`. Changing
the task or the method after measuring would invalidate the numbers,
so changes require a new spec version and a fresh measurement.

## The example task

> Build a tiny CLI named `textstat` from this spec: it reads a text
> file path from the command line and prints three lines - the line
> count, the word count, and the character count. It ships counting
> functions covered by unit tests (including empty-input edges) and a
> short usage document. Exit code 2 with a usage message on wrong
> invocation.

This is a tier **M** task (a small feature inside one project, a
handful of files, tests plus docs). The worked result lives in
`examples/session-pass/`.

## The proxy method

Real session token counts are not exposed by every harness, so the
measurement uses the proxy defined in the concept: **the total word
count of the SKILL.md files an agent must load to walk the tier-M
path** of each system, counted with one identical method
(`len(text.split())` in Python) on both sides.

- devpowers tier-M path: using-devpowers, clarify-first,
  plan-to-tasks, build-with-review, test-pragmatic,
  prove-before-done, honest-report.
- superpowers equivalent path: using-superpowers, brainstorming,
  writing-plans, executing-plans, test-driven-development,
  requesting-code-review, verification-before-completion.
  (Measured against a shallow clone of obra/superpowers, main branch,
  5 Dec 2026.)

This is a **proxy**: it measures instruction bulk loaded into
context, not billed tokens. Transcript length and tool output are
excluded on both sides. Results are published as measured, whether
or not the internal target (>= 25% lighter on the tier-M path) is
met.

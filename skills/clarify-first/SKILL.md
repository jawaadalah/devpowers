---
name: clarify-first
description: Use when a build or change request is ambiguous or underspecified - draws out what the user actually wants, with a question budget matched to the task tier.
---

# Clarify first

Most failed builds fail at the request, not at the keyboard. Spend a
few questions up front; they are cheaper than a rebuild. But respect
the budget - endless questioning is its own failure.

## Question budget by tier

- **S**: 0-1 questions. If the change is obvious, ask none and work.
- **M**: at most 3 questions. Ask them together, not one per round.
- **L**: full clarification. End with a short design document the user
  approves before any plan is written.

## What to ask about

Ask only what changes the implementation:

1. **Outcome** - what does success look like, in one sentence?
2. **Boundaries** - what must not change? What is out of scope?
3. **Constraints** - deadlines, dependencies, compatibility, cost.
4. **Evidence** - how will we both know it works when it is done?

Do not ask what the codebase can tell you. Read the code first, then
ask about intent, never about facts you can look up.

## Play it back

Restate your understanding in a few lines before building: goal,
scope, approach, verification. Invite correction. A wrong assumption
corrected here costs a sentence; corrected after the build it costs
the build.

For tier L, the playback is a design document: problem, chosen
approach, rejected alternatives with reasons, data flow, risks, and
the verification plan. Get explicit approval. Silence is not approval.

## When not to ask

If the user gave a precise, bounded instruction ("rename X to Y in
file Z"), execute it. Clarification is for ambiguity, not a ritual.
State your interpretation in your report instead, so it can be
corrected in one word.

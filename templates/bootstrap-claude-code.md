## devpowers workflow

This project uses **devpowers** (skills in `.claude/skills/`). On any
build or change request, load the `using-devpowers` skill first and
follow it: classify the tier (S/M/L), clarify, plan through the tool,
record evidence with `devpowers.py session run`, and never claim
completion without a gate verdict from `devpowers.py check`.

Priority: the user's explicit instructions and this project's rules
outrank devpowers. If the user says "without devpowers", skip the
workflow for that session.

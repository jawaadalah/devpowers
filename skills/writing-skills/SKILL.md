---
name: writing-skills
description: Use when creating or changing a devpowers skill - the format contract, trigger wording, size caps, and lint checks every skill must pass.
---

# Writing skills

A skill is a small, sharp instruction set an agent loads at the
moment it becomes relevant. Write for that moment: the reader is
mid-task, busy, and will skim. Every sentence must earn its place.

## The contract

Each skill is a folder named exactly after the skill, containing
`SKILL.md`:

```markdown
---
name: my-skill
description: Use when <the triggering situation> - <what it does>.
---

# My skill
...
```

- Frontmatter `name` must equal the folder name.
- `description` is the trigger, not a summary. It starts with
  "Use when" and names the concrete situation. Agents choose skills
  by description alone; a vague description means a skill that
  fires late, wrongly, or never.
- Optional reference files live beside `SKILL.md` and are linked
  from it; they load only when the stage needs them.

## Size caps (enforced by lint and selftest)

- `SKILL.md`: at most 900 words. The bootstrap skill
  (using-devpowers): at most ~320 words (~400 tokens).
- Each reference file: at most 1,500 words.
- If you need more room, you are probably writing two skills or
  documenting instead of instructing. Split, or move background
  into a reference and keep the core steps in `SKILL.md`.

## Content rules

- Imperative, concrete steps. Name real commands, files, and
  checks; "verify it works" is not a step, the command that
  verifies is.
- One worked example beats three paragraphs of explanation.
- State the failure the skill prevents. Skills written against a
  real failure mode stay sharp; skills written from imagination
  go soft.
- No motivational filler, no restating the description, no
  duplicating another skill - link to it instead.

## Before it ships

Run `python3 devpowers.py lint`. It checks the frontmatter, the
name/folder match, trigger wording, the caps, and forbidden words.
Then test the trigger: describe the target situation to a fresh
session in your own words and confirm this skill is the one that
should load - and that neighbouring skills should not.

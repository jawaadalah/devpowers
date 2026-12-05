#!/usr/bin/env python3
"""devpowers conformance suite. Drives devpowers.py end-to-end in
temporary projects and checks every acceptance scenario of the design:
the gate passes proven work and catches unproven, stale, tampered,
under-tiered, and unapproved work. Pure standard library."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "devpowers.py"
PY = sys.executable

RESULTS = []


def tool(args, cwd, expect_fail=False):
    proc = subprocess.run([PY, str(TOOL)] + args, cwd=str(cwd),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True)
    return proc


def record(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print("%s %s%s" % ("PASS" if ok else "FAIL", name,
                       (" - " + detail) if detail and not ok else ""))


def write_project(root, n_files=2):
    root = Path(root)
    files = []
    for i in range(1, n_files + 1):
        name = "mod%d.py" % i
        (root / name).write_text("VALUE_%d = %d\n" % (i, i))
        files.append(name)
    (root / "test_all.py").write_text(
        "import unittest\n\n"
        "class T(unittest.TestCase):\n"
        "    def test_ok(self):\n"
        "        self.assertTrue(True)\n\n"
        "if __name__ == '__main__':\n"
        "    unittest.main()\n")
    return files


def make_plan(root, tier, tasks, new_project=False):
    args = ["plan", "new", "--tier", tier, "--dir", str(root)]
    if new_project:
        args.append("--new-project")
    assert tool(args, root).returncode == 0
    for tid, title, files, risk in tasks:
        a = ["plan", "add", "--id", tid, "--title", title,
             "--files", ",".join(files), "--risk", risk,
             "--dir", str(root)]
        assert tool(a, root).returncode == 0


def start(root):
    p = tool(["session", "start", "--dir", str(root)], root)
    assert p.returncode == 0, p.stderr
    return p.stdout.split("session started: ")[1].split(" ")[0]


def run_task(root, tid):
    p = tool(["session", "run", "--task", tid, "--dir", str(root),
              "--", PY, "test_all.py"], root)
    assert p.returncode == 0, p.stdout + p.stderr


def write_review(root, tid, verdict="PASS"):
    rdir = Path(root) / "reviews"
    rdir.mkdir(exist_ok=True)
    body = ("# Review %s\n\nTask: %s\n\nChecked the change against the "
            "plan and the diff. Files match the declared list, the "
            "recorded test run covers the changed behavior, and no "
            "undeclared files were touched. Findings: none critical, "
            "one minor style note recorded and accepted.\n\n"
            "VERDICT: %s\n" % (tid, tid, verdict))
    f = rdir / ("%s.md" % tid)
    f.write_text(body)
    assert len(body) > 200
    return "reviews/%s.md" % tid


def check(root):
    return tool(["check", "--dir", str(root)], root)


def verdict_of(root):
    return json.loads((Path(root) / ".devpowers" / "verdict.json")
                      .read_text())


# ----------------------------------------------------------------------
def t_lint_shipped():
    p = tool(["lint"], HERE)
    record("lint: shipped skills clean", p.returncode == 0, p.stdout)


def t_init_idempotent():
    with tempfile.TemporaryDirectory() as td:
        for _ in range(2):
            p = tool(["init", "--dir", td], td)
            assert p.returncode == 0, p.stderr
        root = Path(td)
        ok = (root / ".claude" / "skills" / "using-devpowers"
              / "SKILL.md").is_file()
        ok = ok and (root / "skills" / "honest-report"
                     / "SKILL.md").is_file()
        cla = (root / "CLAUDE.md").read_text()
        age = (root / "AGENTS.md").read_text()
        ok = ok and cla.count("devpowers:bootstrap:start") == 1
        ok = ok and age.count("devpowers:bootstrap:start") == 1
        gi = (root / ".gitignore").read_text()
        ok = ok and gi.count(".devpowers/sessions/") == 1
        record("init: installs claude-code + generic, idempotent", ok)


def t_full_pass():
    with tempfile.TemporaryDirectory() as td:
        files = write_project(td, 2)
        make_plan(td, "M", [("T1", "first module", files[:1], "normal"),
                            ("T2", "second module", files[1:], "normal")])
        start(td)
        run_task(td, "T1")
        run_task(td, "T2")
        rel = write_review(td, "T2")
        tool(["session", "note", "--review", "T2", "--file", rel,
              "--dir", td], td)
        tool(["session", "end", "--dir", td], td)
        p = check(td)
        v = verdict_of(td)
        record("gate: complete journal -> PASS",
               p.returncode == 0 and v["verdict"] == "PASS",
               p.stdout)


def t_manual_claim_fails():
    with tempfile.TemporaryDirectory() as td:
        files = write_project(td, 1)
        make_plan(td, "S", [("T1", "only module", files, "normal")])
        start(td)
        tool(["session", "note", "tests all pass, work is done",
              "--dir", td], td)
        tool(["session", "end", "--dir", td], td)
        p = check(td)
        record("gate: manual claim without runner -> FAIL",
               p.returncode == 2 and verdict_of(td)["verdict"] == "FAIL",
               p.stdout)


def t_stale_fails():
    with tempfile.TemporaryDirectory() as td:
        files = write_project(td, 1)
        make_plan(td, "S", [("T1", "only module", files, "normal")])
        start(td)
        run_task(td, "T1")
        (Path(td) / files[0]).write_text("VALUE_1 = 999  # edited later\n")
        tool(["session", "end", "--dir", td], td)
        p = check(td)
        record("gate: stale evidence -> FAIL",
               p.returncode == 2 and "stale" in p.stdout, p.stdout)


def t_tampered_chain_fails():
    with tempfile.TemporaryDirectory() as td:
        files = write_project(td, 1)
        make_plan(td, "S", [("T1", "only module", files, "normal")])
        sid = start(td)
        run_task(td, "T1")
        tool(["session", "end", "--dir", td], td)
        jp = Path(td) / ".devpowers" / "sessions" / (sid + ".jsonl")
        lines = jp.read_text().splitlines()
        entry = json.loads(lines[1])
        entry["exit"] = 1  # rewrite history: pretend the run failed->passed
        entry["output_tail"] = "forged"
        lines[1] = json.dumps(entry, sort_keys=True)
        jp.write_text("\n".join(lines) + "\n")
        p = check(td)
        record("gate: tampered hash chain -> FAIL",
               p.returncode == 2 and "chain" in p.stdout.lower(),
               p.stdout)


def t_missing_review_L_fails():
    with tempfile.TemporaryDirectory() as td:
        files = write_project(td, 1)
        make_plan(td, "L", [("T1", "only module", files, "normal")])
        start(td)
        run_task(td, "T1")
        tool(["session", "end", "--dir", td], td)
        p = check(td)
        record("gate: missing review at tier L -> FAIL",
               p.returncode == 2 and verdict_of(td)["verdict"] == "FAIL",
               p.stdout)


def t_floor_fails():
    with tempfile.TemporaryDirectory() as td:
        files = write_project(td, 6)
        make_plan(td, "S", [("T1", "wide change", files, "normal")])
        start(td)
        for i, f in enumerate(files, 1):
            (Path(td) / f).write_text("VALUE_%d = %d  # changed\n"
                                      % (i, i * 10))
        run_task(td, "T1")
        tool(["session", "end", "--dir", td], td)
        p = check(td)
        record("gate: tier S for a 6-file change -> FAIL (floor)",
               p.returncode == 2 and "floor" in p.stdout, p.stdout)


def t_risk_approval():
    with tempfile.TemporaryDirectory() as td:
        files = write_project(td, 1)
        make_plan(td, "M", [("T1", "publish it", files, "external")])
        start(td)
        run_task(td, "T1")
        rel = write_review(td, "T1")
        tool(["session", "note", "--review", "T1", "--file", rel,
              "--dir", td], td)
        tool(["session", "end", "--dir", td], td)
        p = check(td)
        ok1 = p.returncode == 2 and "approval" in p.stdout
    with tempfile.TemporaryDirectory() as td:
        files = write_project(td, 1)
        make_plan(td, "M", [("T1", "publish it", files, "external")])
        start(td)
        tool(["session", "approve", "--task", "T1", "--by", "user",
              "--dir", td], td)
        run_task(td, "T1")
        rel = write_review(td, "T1")
        tool(["session", "note", "--review", "T1", "--file", rel,
              "--dir", td], td)
        tool(["session", "end", "--dir", td], td)
        p = check(td)
        ok2 = p.returncode == 0 and verdict_of(td)["verdict"] == "PASS"
    record("gate: external risk needs approval (without -> FAIL, "
           "with -> PASS)", ok1 and ok2)


def t_open_session_incomplete():
    with tempfile.TemporaryDirectory() as td:
        files = write_project(td, 1)
        make_plan(td, "S", [("T1", "only module", files, "normal")])
        start(td)
        run_task(td, "T1")
        p = check(td)
        record("gate: open session -> INCOMPLETE (exit 3)",
               p.returncode == 3
               and verdict_of(td)["verdict"] == "INCOMPLETE", p.stdout)


def t_corrupt_plan_graceful():
    with tempfile.TemporaryDirectory() as td:
        dp = Path(td) / ".devpowers"
        dp.mkdir()
        (dp / "plan.json").write_text("{ this is not json")
        p = check(td)
        record("robustness: corrupt plan reported gracefully",
               p.returncode != 0 and "Traceback" not in p.stderr
               and "corrupt" in p.stderr, p.stderr[:200])


def t_corrupt_journal_graceful():
    with tempfile.TemporaryDirectory() as td:
        files = write_project(td, 1)
        make_plan(td, "S", [("T1", "only module", files, "normal")])
        sid = start(td)
        jp = Path(td) / ".devpowers" / "sessions" / (sid + ".jsonl")
        with jp.open("a") as fh:
            fh.write("not json at all\n")
        p = tool(["session", "status", "--dir", td], td)
        record("robustness: corrupt journal reported gracefully",
               p.returncode != 0 and "Traceback" not in p.stderr
               and "corrupt" in p.stderr, p.stderr[:200])


def _bad_skills(base, mutate):
    sdir = Path(base) / "skills"
    good = sdir / "good-skill"
    good.mkdir(parents=True)
    (good / "SKILL.md").write_text(
        "---\nname: good-skill\ndescription: Use when testing lint "
        "behaviour in a temporary skills directory.\n---\n\n# Good\n\n"
        + "word " * 60 + "\n")
    mutate(sdir)
    return sdir


def t_lint_overlong():
    with tempfile.TemporaryDirectory() as td:
        def mutate(sdir):
            bad = sdir / "long-skill"
            bad.mkdir()
            (bad / "SKILL.md").write_text(
                "---\nname: long-skill\ndescription: Use when testing "
                "that an overlong skill is caught by lint checks.\n"
                "---\n\n# Long\n\n" + "filler " * 950 + "\n")
        sdir = _bad_skills(td, mutate)
        p = tool(["lint", "--skills-dir", str(sdir)], td)
        record("lint: overlong skill caught",
               p.returncode == 2 and "cap" in p.stdout, p.stdout)


def t_lint_bad_frontmatter():
    with tempfile.TemporaryDirectory() as td:
        def mutate(sdir):
            bad = sdir / "broken-skill"
            bad.mkdir()
            (bad / "SKILL.md").write_text(
                "---\nname: some-other-name\ndescription: Use when "
                "testing that a name mismatch is caught by lint.\n"
                "---\n\n# Broken\n\nbody\n")
        sdir = _bad_skills(td, mutate)
        p = tool(["lint", "--skills-dir", str(sdir)], td)
        record("lint: frontmatter name mismatch caught",
               p.returncode == 2 and "folder name" in p.stdout, p.stdout)


def main():
    tests = [t_lint_shipped, t_init_idempotent, t_full_pass,
             t_manual_claim_fails, t_stale_fails, t_tampered_chain_fails,
             t_missing_review_L_fails, t_floor_fails, t_risk_approval,
             t_open_session_incomplete, t_corrupt_plan_graceful,
             t_corrupt_journal_graceful, t_lint_overlong,
             t_lint_bad_frontmatter]
    for t in tests:
        try:
            t()
        except Exception as exc:  # a crashed test is a failed test
            record(t.__name__, False, "exception: %r" % exc)
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    print("\nselftest: %d/%d passed" % (passed, len(RESULTS)))
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())

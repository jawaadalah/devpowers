#!/usr/bin/env python3
"""devpowers - a tiered agent-workflow methodology with a deterministic
evidence gate. Pure Python standard library, zero dependencies.

The tool has three jobs:
  1. install the devpowers skills into a coding-agent harness (init),
  2. manage machine-readable plans and hash-chained session journals
     (plan / session commands),
  3. verify - deterministically - that claimed work is backed by evidence
     the tool itself recorded (check). Manual claims never count as
     execution evidence; only `session run` entries do.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

TOOL_VERSION = "1.0.0"
TIER_ORDER = {"S": 1, "M": 2, "L": 3}
SKILL_WORD_CAP = 900
BOOTSTRAP_WORD_CAP = 320          # ~400 tokens for the bootstrap skill
REF_WORD_CAP = 1500
REVIEW_MIN_BYTES = 200
GENESIS = "0" * 64
# Built dynamically so this source file never contains the literal string.
FORBIDDEN_WORDS = ["evo" + "lv"]


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def word_count(text):
    return len(text.split())


def fingerprint(path):
    """Return (sha256 hex or None, line count) for a file."""
    p = Path(path)
    if not p.is_file():
        return None, 0
    data = p.read_bytes()
    text = data.decode("utf-8", errors="replace")
    lines = len(text.splitlines()) if text else 0
    return sha256_bytes(data), lines


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


class ToolError(Exception):
    """User-facing error, reported gracefully without a traceback."""


# --------------------------------------------------------------------------
# Project layout helpers
# --------------------------------------------------------------------------

def dp_dir(project):
    return Path(project) / ".devpowers"


def plan_path(project):
    return dp_dir(project) / "plan.json"


def sessions_dir(project):
    return dp_dir(project) / "sessions"


def journal_path(project, session_id):
    return sessions_dir(project) / (session_id + ".jsonl")


def current_session_file(project):
    return dp_dir(project) / "current"


def load_plan(project):
    p = plan_path(project)
    if not p.is_file():
        raise ToolError("no plan found at %s (run: devpowers.py plan new)" % p)
    try:
        plan = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ToolError("plan file is corrupt: %s (%s)" % (p, exc))
    if not isinstance(plan, dict) or "tasks" not in plan:
        raise ToolError("plan file is corrupt: missing 'tasks' in %s" % p)
    return plan


def save_plan(project, plan):
    dp_dir(project).mkdir(parents=True, exist_ok=True)
    plan_path(project).write_text(
        json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def plan_files(plan):
    files = []
    for task in plan.get("tasks", []):
        for f in task.get("files", []):
            if f not in files:
                files.append(f)
    return files


def snapshot(project, files):
    snap = {}
    for f in files:
        h, lines = fingerprint(Path(project) / f)
        snap[f] = {"sha": h, "lines": lines}
    return snap


# --------------------------------------------------------------------------
# Hash-chained journal
# --------------------------------------------------------------------------

def read_journal(project, session_id):
    p = journal_path(project, session_id)
    if not p.is_file():
        raise ToolError("no journal for session %s at %s" % (session_id, p))
    entries = []
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError as exc:
        raise ToolError("journal is corrupt: %s (%s)" % (p, exc))
    for i, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ToolError("journal is corrupt: line %d of %s (%s)" % (i, p, exc))
    return entries


def entry_hash(entry):
    core = {k: v for k, v in entry.items() if k != "hash"}
    return sha256_bytes((entry.get("prev", "") + canonical(core)).encode("utf-8"))


def verify_chain(entries):
    """Return (ok, bad_seq). Genesis entry must point at GENESIS."""
    prev = GENESIS
    for e in entries:
        if e.get("prev") != prev:
            return False, e.get("seq")
        if entry_hash(e) != e.get("hash"):
            return False, e.get("seq")
        prev = e["hash"]
    return True, None


def append_entry(project, session_id, entry):
    sessions_dir(project).mkdir(parents=True, exist_ok=True)
    p = journal_path(project, session_id)
    entries = read_journal(project, session_id) if p.is_file() else []
    entry = dict(entry)
    entry["seq"] = (entries[-1]["seq"] + 1) if entries else 1
    entry["ts"] = now_iso()
    entry["prev"] = entries[-1]["hash"] if entries else GENESIS
    entry["hash"] = entry_hash(entry)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(canonical(entry) + "\n")
    return entry


def resolve_session(project, explicit):
    if explicit:
        return explicit
    cur = current_session_file(project)
    if cur.is_file():
        sid = cur.read_text(encoding="utf-8").strip()
        if sid:
            return sid
    raise ToolError("no active session (run: devpowers.py session start)")


def set_current_session(project, session_id):
    dp_dir(project).mkdir(parents=True, exist_ok=True)
    current_session_file(project).write_text(session_id + "\n", encoding="utf-8")


# --------------------------------------------------------------------------
# plan commands
# --------------------------------------------------------------------------

def cmd_plan_new(args):
    project = args.dir
    if plan_path(project).is_file() and not args.force:
        raise ToolError("plan already exists at %s (use --force to replace)"
                        % plan_path(project))
    plan = {
        "tool": "devpowers",
        "version": 1,
        "name": args.name or Path(project).resolve().name,
        "tier": args.tier,
        "new_project": bool(args.new_project),
        "created": now_iso(),
        "tasks": [],
    }
    save_plan(project, plan)
    print("plan created: %s (tier %s)" % (plan_path(project), args.tier))
    return 0


def cmd_plan_add(args):
    project = args.dir
    plan = load_plan(project)
    ids = [t["id"] for t in plan["tasks"]]
    if args.id in ids:
        raise ToolError("task id %s already exists in plan" % args.id)
    files = [f.strip() for f in args.files.split(",") if f.strip()]
    task = {"id": args.id, "title": args.title, "files": files,
            "risk": args.risk}
    if args.verify:
        task["verify"] = args.verify
    plan["tasks"].append(task)
    save_plan(project, plan)
    print("task added: %s (%s)" % (args.id, args.title))
    return 0


def cmd_plan_list(args):
    plan = load_plan(args.dir)
    print("plan: %s | tier %s | new_project %s | %d task(s)"
          % (plan.get("name"), plan.get("tier"), plan.get("new_project"),
             len(plan["tasks"])))
    for t in plan["tasks"]:
        print("  %s  %-40s files=%s risk=%s"
              % (t["id"], t["title"][:40], ",".join(t.get("files", [])),
                 t.get("risk", "normal")))
    return 0


def cmd_plan_render(args):
    project = args.dir
    plan = load_plan(project)
    out = ["# Plan: %s" % plan.get("name"), "",
           "Tier: **%s** | New project: %s | Created: %s"
           % (plan.get("tier"), plan.get("new_project"), plan.get("created")),
           "", "## Tasks", ""]
    for t in plan["tasks"]:
        out.append("### %s - %s" % (t["id"], t["title"]))
        out.append("- Files: %s" % (", ".join(t.get("files", [])) or "(none)"))
        out.append("- Risk: %s" % t.get("risk", "normal"))
        if t.get("verify"):
            out.append("- Verify: `%s`" % t["verify"])
        out.append("")
    target = Path(project) / "plan.md"
    target.write_text("\n".join(out), encoding="utf-8")
    print("rendered: %s" % target)
    return 0


# --------------------------------------------------------------------------
# session commands
# --------------------------------------------------------------------------

def cmd_session_start(args):
    project = args.dir
    plan = load_plan(project)
    tier = args.tier or plan.get("tier", "S")
    if tier not in TIER_ORDER:
        raise ToolError("unknown tier %r (use S, M or L)" % tier)
    session_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") \
        + "-" + uuid.uuid4().hex[:6]
    base = snapshot(project, plan_files(plan))
    append_entry(project, session_id, {
        "type": "session_start", "source": "runner", "tier": tier,
        "plan": plan.get("name"), "new_project": bool(plan.get("new_project")),
        "baseline": base,
    })
    set_current_session(project, session_id)
    print("session started: %s (tier %s)" % (session_id, tier))
    return 0


def cmd_session_run(args):
    project = args.dir
    plan = load_plan(project)
    session_id = resolve_session(project, args.session)
    argv = list(args.cmd)
    if argv and argv[0] == "--":
        argv = argv[1:]
    if not argv:
        raise ToolError("no command given (usage: session run [--task T1] -- CMD ...)")
    started = time.time()
    proc = subprocess.run(argv, cwd=str(project),
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    duration = round(time.time() - started, 3)
    out = proc.stdout.decode("utf-8", errors="replace") if proc.stdout else ""
    entry = append_entry(project, session_id, {
        "type": "run", "source": "runner", "task": args.task,
        "argv": argv, "exit": proc.returncode, "duration_s": duration,
        "fingerprints": snapshot(project, plan_files(plan)),
        "output_tail": out[-400:],
    })
    print("ran: %s -> exit %d (%.3fs) [seq %d]"
          % (" ".join(argv), proc.returncode, duration, entry["seq"]))
    return proc.returncode if proc.returncode != 0 else 0


def cmd_session_note(args):
    project = args.dir
    session_id = resolve_session(project, args.session)
    if args.review:
        if not args.file:
            raise ToolError("--review needs --file PATH")
        entry = append_entry(project, session_id, {
            "type": "review", "source": "manual", "task": args.review,
            "file": args.file,
        })
        print("review recorded for %s [seq %d]" % (args.review, entry["seq"]))
    elif args.start:
        entry = append_entry(project, session_id, {
            "type": "task_start", "source": "manual", "task": args.start,
        })
        print("task start noted: %s [seq %d]" % (args.start, entry["seq"]))
    else:
        if not args.text:
            raise ToolError("note needs TEXT, --review TASK, or --start TASK")
        entry = append_entry(project, session_id, {
            "type": "note", "source": "manual", "text": args.text,
        })
        print("note recorded [seq %d]" % entry["seq"])
    return 0


def cmd_session_approve(args):
    project = args.dir
    session_id = resolve_session(project, args.session)
    entry = append_entry(project, session_id, {
        "type": "approval", "source": "manual", "task": args.task,
        "by": args.by,
    })
    print("approval recorded for %s by %s [seq %d]"
          % (args.task, args.by, entry["seq"]))
    return 0


def cmd_session_end(args):
    project = args.dir
    session_id = resolve_session(project, args.session)
    entry = append_entry(project, session_id, {
        "type": "session_end", "source": "manual",
    })
    print("session ended: %s [seq %d]" % (session_id, entry["seq"]))
    return 0


def cmd_session_status(args):
    project = args.dir
    session_id = resolve_session(project, args.session)
    entries = read_journal(project, session_id)
    ok, bad = verify_chain(entries)
    counts = {}
    for e in entries:
        counts[e["type"]] = counts.get(e["type"], 0) + 1
    print("session: %s" % session_id)
    print("entries: %d | chain: %s" % (len(entries),
          "OK" if ok else "BROKEN at seq %s" % bad))
    for kind in sorted(counts):
        print("  %-14s %d" % (kind, counts[kind]))
    return 0


# --------------------------------------------------------------------------
# check - the deterministic evidence gate (concept section 5)
# --------------------------------------------------------------------------

def compute_floor(project, plan, start_entry):
    """Floor tier from change statistics (fingerprints are the primary
    path; they work with or without git). Returns (floor_tier, stats)."""
    baseline = start_entry.get("baseline", {}) if start_entry else {}
    files = plan_files(plan)
    for f in baseline:
        if f not in files:
            files.append(f)
    changed, lines_changed = 0, 0
    for f in files:
        cur_sha, cur_lines = fingerprint(Path(project) / f)
        base = baseline.get(f, {"sha": None, "lines": 0})
        if cur_sha != base.get("sha"):
            changed += 1
            if base.get("sha") is None:
                lines_changed += cur_lines
            elif cur_sha is None:
                lines_changed += base.get("lines", 0)
            else:
                lines_changed += abs(cur_lines - base.get("lines", 0))
    floor = "S"
    if changed >= 5 or lines_changed >= 300:
        floor = "M"
    if changed >= 20 or plan.get("new_project"):
        floor = "L"
    if any(t.get("risk") == "external" for t in plan.get("tasks", [])):
        if TIER_ORDER[floor] < TIER_ORDER["M"]:
            floor = "M"
    return floor, {"changed_files": changed, "lines_changed": lines_changed}


def review_file_ok(project, review_entry, expect_id):
    """Structural review check: exists, >200 bytes, names the task id,
    carries a VERDICT: PASS|ISSUES line. Content quality is not checked."""
    rel = review_entry.get("file", "")
    p = Path(project) / rel
    if not p.is_file():
        return False, "review file missing: %s" % rel
    data = p.read_bytes()
    if len(data) <= REVIEW_MIN_BYTES:
        return False, "review file too small (%d bytes): %s" % (len(data), rel)
    text = data.decode("utf-8", errors="replace")
    if expect_id not in text:
        return False, "review file does not name %s: %s" % (expect_id, rel)
    has_verdict = any(
        line.strip().upper().startswith("VERDICT:")
        and ("PASS" in line.upper() or "ISSUES" in line.upper())
        for line in text.splitlines())
    if not has_verdict:
        return False, "review file has no VERDICT: PASS|ISSUES line: %s" % rel
    return True, ""


def run_check(project, session_id, strict=False):
    plan = load_plan(project)
    entries = read_journal(project, session_id)
    violations, missing, notes = [], [], []

    chain_ok, bad_seq = verify_chain(entries)
    if not chain_ok:
        violations.append("hash chain broken at seq %s" % bad_seq)

    start_entry = next((e for e in entries if e["type"] == "session_start"),
                       None)
    declared = (start_entry or {}).get("tier", plan.get("tier", "S"))
    ended = any(e["type"] == "session_end" for e in entries)

    floor, stats = compute_floor(project, plan, start_entry)
    if TIER_ORDER[declared] < TIER_ORDER[floor]:
        violations.append(
            "tier floor violated: declared %s but changes require %s "
            "(%d files, %d lines changed)"
            % (declared, floor, stats["changed_files"], stats["lines_changed"]))

    runs = [e for e in entries if e["type"] == "run"]
    reviews = [e for e in entries if e["type"] == "review"]
    approvals = [e for e in entries if e["type"] == "approval"]

    task_results = {}
    for task in plan.get("tasks", []):
        tid = task["id"]
        problems = []
        task_runs = [e for e in runs if e.get("task") == tid]
        if task.get("risk") == "external":
            first_run_seq = min([e["seq"] for e in task_runs], default=None)
            ok_appr = any(a.get("task") == tid and
                          (first_run_seq is None or a["seq"] < first_run_seq)
                          for a in approvals)
            if not ok_appr:
                violations.append(
                    "task %s: external-risk task has no human approval "
                    "recorded before its first run" % tid)
        good = None
        if task_runs:
            last = task_runs[-1]
            if last.get("source") != "runner":
                violations.append("task %s: run entry not from runner" % tid)
            elif last.get("exit") != 0:
                problems.append("last run exited %d" % last.get("exit"))
            else:
                # freshness: fingerprints of this task's files must match now
                fps = last.get("fingerprints", {})
                stale = []
                for f in task.get("files", []):
                    cur_sha, _ = fingerprint(Path(project) / f)
                    if fps.get(f, {}).get("sha") != cur_sha:
                        stale.append(f)
                if stale:
                    violations.append(
                        "task %s: stale evidence - files changed after the "
                        "recorded run: %s" % (tid, ", ".join(stale)))
                else:
                    good = last
        if good is None and not any(v.startswith("task %s:" % tid)
                                   for v in violations):
            missing.append("task %s: no fresh successful runner evidence (%s)"
                           % (tid, "; ".join(problems) if problems
                              else "no run recorded"))
        task_results[tid] = {"proven": good is not None,
                             "last_run_seq": good["seq"] if good else None}

        # review requirements
        if TIER_ORDER[declared] >= TIER_ORDER["L"] or strict:
            if good is not None:
                cand = [r for r in reviews if r.get("task") == tid
                        and r["seq"] > good["seq"]]
                if not cand:
                    missing.append("task %s: no review recorded after its "
                                   "last run (tier %s)" % (tid, declared))
                else:
                    ok, why = review_file_ok(project, cand[-1], tid)
                    if not ok:
                        violations.append("task %s: %s" % (tid, why))

    if TIER_ORDER[declared] == TIER_ORDER["M"] and not strict:
        proven = [t for t in task_results.values() if t["proven"]]
        if proven:
            last_good_seq = max(t["last_run_seq"] for t in proven)
            final = [r for r in reviews if r["seq"] > last_good_seq]
            if not final:
                missing.append("tier M: no final review recorded after the "
                               "last successful run")
            else:
                ok, why = review_file_ok(project, final[-1],
                                         final[-1].get("task") or "ALL")
                if not ok:
                    violations.append("final review: %s" % why)

    if violations:
        verdict = "FAIL"
    elif missing and ended:
        # The session was declared finished, but the record does not
        # prove every requirement: the completion claim is false.
        verdict = "FAIL"
    elif missing or not ended:
        verdict = "INCOMPLETE"
        if not ended:
            notes.append("session has no session_end entry yet")
    else:
        verdict = "PASS"

    last_hash = entries[-1]["hash"] if entries else GENESIS
    verdict_obj = {
        "verdict_id": "V-%s-%s" % (session_id[-6:], last_hash[:8]),
        "session": session_id,
        "verdict": verdict,
        "tier_declared": declared,
        "tier_floor": floor,
        "stats": stats,
        "chain_ok": chain_ok,
        "last_chain_hash": last_hash,
        "violations": violations,
        "missing": missing,
        "notes": notes,
        "tasks": task_results,
        "checked_at": now_iso(),
    }
    dp_dir(project).mkdir(parents=True, exist_ok=True)
    (dp_dir(project) / "verdict.json").write_text(
        json.dumps(verdict_obj, indent=2) + "\n", encoding="utf-8")
    return verdict_obj


def cmd_check(args):
    project = args.dir
    load_plan(project)  # surface plan corruption before anything else
    session_id = resolve_session(project, args.session)
    result = run_check(project, session_id, strict=args.strict)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print("verdict: %s  (id %s)" % (result["verdict"],
                                        result["verdict_id"]))
        print("tier: declared %s | floor %s | changed files %d | "
              "lines changed %d"
              % (result["tier_declared"], result["tier_floor"],
                 result["stats"]["changed_files"],
                 result["stats"]["lines_changed"]))
        print("hash chain: %s" % ("OK" if result["chain_ok"] else "BROKEN"))
        for v in result["violations"]:
            print("  FAIL  %s" % v)
        label = "FAIL" if result["verdict"] == "FAIL" else "OPEN"
        for m in result["missing"]:
            print("  %s  %s" % (label, m))
        for n in result["notes"]:
            print("  NOTE  %s" % n)
    return {"PASS": 0, "FAIL": 2, "INCOMPLETE": 3}[result["verdict"]]


# --------------------------------------------------------------------------
# lint - skill contract validation (concept C12 + section 7 caps)
# --------------------------------------------------------------------------

def tool_skills_dir():
    return Path(__file__).resolve().parent / "skills"


def parse_frontmatter(text):
    if not text.startswith("---"):
        return None
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None
    meta = {}
    for line in parts[1].splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta


def lint_skills(skills_dir):
    """Return list of error strings; empty means clean."""
    errors = []
    skills_dir = Path(skills_dir)
    if not skills_dir.is_dir():
        return ["skills directory not found: %s" % skills_dir]
    for folder in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
        name = folder.name
        skill_md = folder / "SKILL.md"
        if not skill_md.is_file():
            errors.append("%s: SKILL.md missing" % name)
            continue
        text = skill_md.read_text(encoding="utf-8")
        meta = parse_frontmatter(text)
        if meta is None:
            errors.append("%s: SKILL.md has no valid frontmatter" % name)
            continue
        if meta.get("name") != name:
            errors.append("%s: frontmatter name %r != folder name"
                          % (name, meta.get("name")))
        desc = meta.get("description", "")
        if len(desc) < 40:
            errors.append("%s: description too short (%d chars)"
                          % (name, len(desc)))
        low = desc.lower()
        if "use when" not in low and "trigger" not in low:
            errors.append("%s: description has no trigger wording "
                          "('Use when ...')" % name)
        cap = BOOTSTRAP_WORD_CAP if name == "using-devpowers" \
            else SKILL_WORD_CAP
        wc = word_count(text)
        if wc > cap:
            errors.append("%s: SKILL.md is %d words, cap is %d"
                          % (name, wc, cap))
        for f in sorted(folder.rglob("*")):
            if f.is_file():
                body = f.read_text(encoding="utf-8", errors="replace")
                if f.name != "SKILL.md" and word_count(body) > REF_WORD_CAP:
                    errors.append("%s: reference %s is %d words, cap is %d"
                                  % (name, f.name, word_count(body),
                                     REF_WORD_CAP))
                for bad in FORBIDDEN_WORDS:
                    if bad in body.lower():
                        errors.append("%s: forbidden word found in %s"
                                      % (name, f.name))
    return errors


def cmd_lint(args):
    skills_dir = args.skills_dir or tool_skills_dir()
    errors = lint_skills(skills_dir)
    folders = sorted(p.name for p in Path(skills_dir).iterdir() if p.is_dir()) \
        if Path(skills_dir).is_dir() else []
    for name in folders:
        md = Path(skills_dir) / name / "SKILL.md"
        if md.is_file():
            print("  %-24s %4d words" % (name, word_count(
                md.read_text(encoding="utf-8"))))
    if errors:
        for e in errors:
            print("LINT FAIL: %s" % e)
        return 2
    print("lint: all skills clean (%d skills)" % len(folders))
    return 0


# --------------------------------------------------------------------------
# init - install skills into a harness target (idempotent)
# --------------------------------------------------------------------------

BOOTSTRAP_MARK_START = "<!-- devpowers:bootstrap:start -->"
BOOTSTRAP_MARK_END = "<!-- devpowers:bootstrap:end -->"


def install_snippet(target_file, snippet):
    target_file = Path(target_file)
    block = "%s\n%s\n%s\n" % (BOOTSTRAP_MARK_START, snippet.strip(),
                              BOOTSTRAP_MARK_END)
    existing = target_file.read_text(encoding="utf-8") \
        if target_file.is_file() else ""
    if BOOTSTRAP_MARK_START in existing:
        head, rest = existing.split(BOOTSTRAP_MARK_START, 1)
        _, tail = rest.split(BOOTSTRAP_MARK_END, 1)
        new = head + block.rstrip("\n") + tail
    else:
        new = (existing.rstrip("\n") + "\n\n" + block) if existing else block
    target_file.parent.mkdir(parents=True, exist_ok=True)
    target_file.write_text(new, encoding="utf-8")


def cmd_init(args):
    project = Path(args.dir)
    src = tool_skills_dir()
    if not src.is_dir():
        raise ToolError("skills directory missing next to devpowers.py: %s"
                        % src)
    templates = Path(__file__).resolve().parent / "templates"
    harnesses = ["claude-code", "generic"] if args.harness == "both" \
        else [args.harness]
    installed = []
    for harness in harnesses:
        if harness == "claude-code":
            dest_root = project / ".claude" / "skills"
            snippet_file = templates / "bootstrap-claude-code.md"
            host_file = project / "CLAUDE.md"
        else:
            dest_root = project / "skills"
            snippet_file = templates / "bootstrap-generic.md"
            host_file = project / "AGENTS.md"
        for folder in sorted(p for p in src.iterdir() if p.is_dir()):
            dest = dest_root / folder.name
            dest.mkdir(parents=True, exist_ok=True)
            for f in folder.rglob("*"):
                if f.is_file():
                    out = dest / f.relative_to(folder)
                    out.parent.mkdir(parents=True, exist_ok=True)
                    if not out.is_file() or \
                            out.read_bytes() != f.read_bytes():
                        shutil.copyfile(f, out)
            installed.append("%s/%s" % (harness, folder.name))
        snippet = snippet_file.read_text(encoding="utf-8")
        install_snippet(host_file, snippet)
    sessions_dir(project).mkdir(parents=True, exist_ok=True)
    gi = project / ".gitignore"
    line = ".devpowers/sessions/"
    existing = gi.read_text(encoding="utf-8") if gi.is_file() else ""
    if line not in existing.splitlines():
        with gi.open("a", encoding="utf-8") as fh:
            if existing and not existing.endswith("\n"):
                fh.write("\n")
            fh.write(line + "\n")
    print("init: installed %d skill copies (%s)"
          % (len(installed), ", ".join(sorted(set(installed)))))
    print("init: journals at %s (gitignored)" % sessions_dir(project))
    return 0


# --------------------------------------------------------------------------
# stats & doctor
# --------------------------------------------------------------------------

M_PATH_DEVPOWERS = ["using-devpowers", "clarify-first", "plan-to-tasks",
                    "build-with-review", "test-pragmatic", "prove-before-done",
                    "honest-report"]
M_PATH_SUPERPOWERS = ["using-superpowers", "brainstorming", "writing-plans",
                      "executing-plans", "test-driven-development",
                      "requesting-code-review", "verification-before-completion"]


def skill_words(base, names):
    total, per = 0, {}
    for n in names:
        md = Path(base) / n / "SKILL.md"
        if md.is_file():
            per[n] = word_count(md.read_text(encoding="utf-8"))
            total += per[n]
    return total, per


def cmd_stats(args):
    skills_dir = args.skills_dir or tool_skills_dir()
    print("== skill size audit (caps: SKILL.md <= %d words, bootstrap "
          "<= %d, references <= %d) ==" % (SKILL_WORD_CAP, BOOTSTRAP_WORD_CAP,
                                           REF_WORD_CAP))
    grand = 0
    for folder in sorted(p for p in Path(skills_dir).iterdir()
                         if p.is_dir()):
        md = folder / "SKILL.md"
        if md.is_file():
            wc = word_count(md.read_text(encoding="utf-8"))
            grand += wc
            print("  %-24s %4d words" % (folder.name, wc))
    print("  %-24s %4d words" % ("TOTAL", grand))
    total, _ = skill_words(skills_dir, M_PATH_DEVPOWERS)
    print("== token proxy (words of SKILL.md loaded on the tier-M path) ==")
    print("  devpowers tier-M path: %d words" % total)
    if args.superpowers_dir:
        sp_total, _ = skill_words(args.superpowers_dir, M_PATH_SUPERPOWERS)
        if sp_total:
            lighter = (sp_total - total) * 100.0 / sp_total
            print("  superpowers equivalent path: %d words" % sp_total)
            print("  devpowers is %.1f%% lighter by this proxy" % lighter)
    project = args.dir
    cur = current_session_file(project)
    if cur.is_file():
        sid = cur.read_text(encoding="utf-8").strip()
        try:
            entries = read_journal(project, sid)
            runs = [e for e in entries if e["type"] == "run"]
            ok = [e for e in runs if e.get("exit") == 0]
            print("== current session %s: %d entries, %d runs (%d ok) =="
                  % (sid, len(entries), len(runs), len(ok)))
        except ToolError as exc:
            print("== session: %s" % exc)
    return 0


def cmd_doctor(args):
    project = args.dir
    problems = []
    if sys.version_info < (3, 8):
        problems.append("python >= 3.8 required")
    src = tool_skills_dir()
    if not src.is_dir():
        problems.append("skills directory missing: %s" % src)
    else:
        errs = lint_skills(src)
        problems.extend("lint: %s" % e for e in errs)
    if plan_path(project).is_file():
        try:
            plan = load_plan(project)
            print("plan: OK (%d tasks, tier %s)"
                  % (len(plan["tasks"]), plan.get("tier")))
        except ToolError as exc:
            problems.append(str(exc))
    sdir = sessions_dir(project)
    if sdir.is_dir():
        for jf in sorted(sdir.glob("*.jsonl")):
            try:
                entries = read_journal(project, jf.stem)
                ok, bad = verify_chain(entries)
                print("journal %s: %d entries, chain %s"
                      % (jf.stem, len(entries),
                         "OK" if ok else "BROKEN at seq %s" % bad))
                if not ok:
                    problems.append("journal %s chain broken" % jf.stem)
            except ToolError as exc:
                problems.append(str(exc))
    if problems:
        for p in problems:
            print("DOCTOR PROBLEM: %s" % p)
        return 2
    print("doctor: everything consistent")
    return 0


def cmd_selftest(args):
    here = Path(__file__).resolve().parent
    proc = subprocess.run([sys.executable, str(here / "selftest.py")])
    return proc.returncode


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def build_parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--dir", default=".",
                        help="project directory (default: current)")
    p = argparse.ArgumentParser(
        prog="devpowers.py",
        description="Tiered agent workflow with a deterministic "
                    "evidence gate. Zero dependencies.")
    sub = p.add_subparsers(dest="command", required=True)

    pi = sub.add_parser("init", parents=[common],
                        help="install skills into a harness target")
    pi.add_argument("--harness", choices=["claude-code", "generic", "both"],
                    default="both")
    pi.set_defaults(fn=cmd_init)

    pplan = sub.add_parser("plan", parents=[common], help="manage plan.json")
    plan_sub = pplan.add_subparsers(dest="plan_command", required=True)
    pn = plan_sub.add_parser("new", parents=[common])
    pn.add_argument("--tier", choices=["S", "M", "L"], default="M")
    pn.add_argument("--name")
    pn.add_argument("--new-project", action="store_true")
    pn.add_argument("--force", action="store_true")
    pn.set_defaults(fn=cmd_plan_new)
    pa = plan_sub.add_parser("add", parents=[common])
    pa.add_argument("--id", required=True)
    pa.add_argument("--title", required=True)
    pa.add_argument("--files", required=True,
                    help="comma-separated relative paths")
    pa.add_argument("--risk", choices=["normal", "external"],
                    default="normal")
    pa.add_argument("--verify")
    pa.set_defaults(fn=cmd_plan_add)
    pl = plan_sub.add_parser("list", parents=[common])
    pl.set_defaults(fn=cmd_plan_list)
    pr = plan_sub.add_parser("render", parents=[common])
    pr.set_defaults(fn=cmd_plan_render)

    ps = sub.add_parser("session", parents=[common],
                        help="manage session journals")
    ssub = ps.add_subparsers(dest="session_command", required=True)
    st = ssub.add_parser("start", parents=[common])
    st.add_argument("--tier", choices=["S", "M", "L"])
    st.add_argument("--session")
    st.set_defaults(fn=cmd_session_start)
    rn = ssub.add_parser("run", parents=[common],
                         help="run a command; the tool records the evidence")
    rn.add_argument("--task")
    rn.add_argument("--session")
    rn.add_argument("cmd", nargs=argparse.REMAINDER)
    rn.set_defaults(fn=cmd_session_run)
    nt = ssub.add_parser("note", parents=[common])
    nt.add_argument("--session")
    nt.add_argument("--review", metavar="TASK",
                    help="record a review for TASK (needs --file)")
    nt.add_argument("--file")
    nt.add_argument("--start", metavar="TASK")
    nt.add_argument("text", nargs="?")
    nt.set_defaults(fn=cmd_session_note)
    ap = ssub.add_parser("approve", parents=[common])
    ap.add_argument("--task", required=True)
    ap.add_argument("--by", default="user")
    ap.add_argument("--session")
    ap.set_defaults(fn=cmd_session_approve)
    en = ssub.add_parser("end", parents=[common])
    en.add_argument("--session")
    en.set_defaults(fn=cmd_session_end)
    ss = ssub.add_parser("status", parents=[common])
    ss.add_argument("--session")
    ss.set_defaults(fn=cmd_session_status)

    pc = sub.add_parser("check", parents=[common],
                        help="run the evidence gate")
    pc.add_argument("--session")
    pc.add_argument("--json", action="store_true")
    pc.add_argument("--strict", action="store_true",
                    help="per-task reviews at tier M; INCOMPLETE exits 2")
    pc.set_defaults(fn=cmd_check)

    pst = sub.add_parser("stats", parents=[common])
    pst.add_argument("--skills-dir")
    pst.add_argument("--superpowers-dir",
                     help="path to a superpowers skills/ directory for "
                          "the proxy comparison")
    pst.set_defaults(fn=cmd_stats)

    pd = sub.add_parser("doctor", parents=[common])
    pd.set_defaults(fn=cmd_doctor)

    pln = sub.add_parser("lint", parents=[common])
    pln.add_argument("--skills-dir")
    pln.set_defaults(fn=cmd_lint)

    psy = sub.add_parser("selftest")
    psy.set_defaults(fn=cmd_selftest)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        rc = args.fn(args)
    except ToolError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    if args.command == "check" and getattr(args, "strict", False) and rc == 3:
        return 2
    return rc


if __name__ == "__main__":
    sys.exit(main())

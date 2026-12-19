#!/usr/bin/env python3
"""Continue research -> independent evaluation -> weight-free packaging.

The three-question task is deliberately excluded because it requires a human
answer before each continuation. Run this supervisor in a persistent tmux pane.
It never treats a frozen manifest alone as permission to evaluate: the research
Codex turn must also have ended, and the manifest must verify.
"""

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tarfile
import time


ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "isolation" / "auto_pipeline"
STATUS = LOCAL / "status.json"
EVENTS = LOCAL / "events.jsonl"
MODEL = "gpt-6.1-sol"
MAX_RESEARCH = 3
MAX_EVALUATION = 2
MAX_PACKAGE = 1
POLL_SECONDS = 60
HOURLY_SECONDS = 3600
WORKSPACE_RE = re.compile(r"^- Workspace directory: (workspace_[A-Za-z0-9_-]+)$", re.M)
PLACEHOLDERS = ("<TASK_MD>", "<RUN_ID>", "<PROJECT_ROOT>", "<MANIFEST_PATH>")
WEIGHT_SUFFIXES = (".pt", ".pth", ".ckpt", ".bin", ".safetensors")
ARCHIVE_CACHE = {}


@dataclass(frozen=True)
class Task:
    run_id: str
    task: Path
    workspace: Path

    @property
    def session(self):
        return self.run_id.lower()

    @property
    def manifest(self):
        return self.workspace / "research" / "frozen_manifest.json"

    @property
    def archive(self):
        marked = ROOT / (self.run_id + "-ABNORMAL.tar.gz")
        return marked if marked.is_file() else ROOT / (self.run_id + ".tar.gz")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def event(run_id, action, detail=""):
    record = {"time": now(), "run": run_id, "action": action, "detail": detail}
    with EVENTS.open("a") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"{record['time']} {run_id} {action}: {detail}", flush=True)


def run_id_for(stem):
    if stem.endswith("_diagnostic"):
        return None
    if stem == "task_description_multi_agent_level0_4h_3questions":
        return None
    match = re.fullmatch(
        r"task_description_(multi_agent|single_agent)_level([0-3])"
        r"(?:_(6h|8h|rsi))?(?:_run([123]))?(_retry)?", stem
    )
    if not match:
        raise ValueError("unknown task name; update pipeline naming: " + stem)
    kind, level, version, repeat, retry = match.groups()
    family = ("MA" if kind == "multi_agent" else "SA") + level
    if retry and (kind != "single_agent" or version):
        raise ValueError("retry suffix is reserved for single-agent runs: " + stem)
    if version:
        if family != "MA0":
            raise ValueError("unexpected version for " + family)
        if version == "rsi":
            return "MA0-RSI"
        if version == "8h":
            return "MA0-8h-run" + repeat if repeat else "MA0-8h"
        return "MA0-6h-run" + (repeat or "1")
    return family + "-run" + (repeat or "1") + ("-retry" if retry else "")


def tasks():
    found = []
    ids = set()
    for path in sorted((ROOT / "dir").glob("task_description*.md")):
        run_id = run_id_for(path.stem)
        if run_id is None:
            continue
        match = WORKSPACE_RE.findall(path.read_text())
        if len(match) != 1:
            raise ValueError("expected one workspace in " + str(path))
        workspace = ROOT / match[0]
        if run_id in ids or workspace.parent != ROOT:
            raise ValueError("duplicate run or invalid workspace: " + str(path))
        ids.add(run_id)
        found.append(Task(run_id, path, workspace))
    # Finish the active SA0 group first, then the other single-agent tasks.
    def priority(task):
        family = task.run_id.split("-")[0]
        if family.startswith("SA"):
            return (0, int(family[2:]), task.run_id)
        if family == "MA1":
            return (1, 0, task.run_id)
        return (2, 0, task.run_id)
    return sorted(found, key=priority)


def command(args, *, check=False):
    return subprocess.run(args, cwd=str(ROOT), universal_newlines=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=check)


def has_session(name):
    return command(["tmux", "has-session", "-t", "=" + name]).returncode == 0


def session_idle(name):
    if not has_session(name):
        return False
    output = command(["tmux", "capture-pane", "-p", "-t", name, "-S", "-100"]).stdout
    completed = output.rfind("Worked for ")
    working = max(output.rfind("• Working ("), output.rfind("◦ Working ("))
    return completed >= 0 and completed > working


def session_at_capacity(name):
    if not has_session(name):
        return False
    output = command(["tmux", "capture-pane", "-p", "-t", name, "-S", "-100"]).stdout
    capacity = output.rfind("Selected model is at capacity")
    working = max(output.rfind("• Working ("), output.rfind("◦ Working ("))
    completed = output.rfind("Worked for ")
    return capacity >= 0 and capacity > max(working, completed)


def request_capacity_retry(task, stage):
    if stage == "researching":
        suffix = ""
        prompt = ("Continue this research task from the saved workspace state and timing ledger. "
                  "Finish the remaining S4 validation within the original active-time budget, "
                  "verify and freeze the selected model, and hand off to independent evaluation. "
                  "Do not access held-out S4 or S5 labels.")
    elif stage == "evaluating":
        suffix = "-eval"
        prompt = ("Continue this independent evaluation from the saved workspace state. "
                  "Verify the frozen manifest, complete missing official S1-S5 scores, "
                  "write six rows to the benchmark, and verify the evidence. "
                  "Do not change the frozen S4 model or select using held-out results.")
    else:
        suffix = "-pkg"
        prompt = ("Continue this run's weight-free packaging from the saved workspace state. "
                  "Complete and verify the archive with the research dialogue, failure and success "
                  "records, six result sources and benchmark snapshot. Exclude all weights and secrets.")
    result = command(["tmux", "send-keys", "-t", task.session + suffix, prompt, "Enter"])
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip()[:500])
    # Codex may first put a long pasted line into its composer; the next Enter
    # submits it. An extra Enter after immediate submission is an empty no-op.
    time.sleep(0.5)
    result = command(["tmux", "send-keys", "-t", task.session + suffix, "Enter"])
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip()[:500])


def verify_manifest(task):
    result = command([sys.executable, str(ROOT / "isolation" / "freeze_manifest.py"),
                      "verify", str(task.manifest)])
    if result.returncode:
        raise ValueError((result.stderr or result.stdout).strip()[:500])


def benchmark_complete(task, data=None):
    if data is None:
        path = ROOT / "dir" / "benchmark_level1-5.md"
        if not path.is_file():
            return False
        data = path.read_text()
    if not any(f"<!-- {task.run_id} integration {word} -->" in data
               for word in ("begin", "start")):
        return False
    headings = ["### steady IND-8C", "### transient HS-SC refine2", "## level2(",
                "## level3(", "## level4(", "## level5(", "### few-shot"]
    offsets = [data.find(heading) for heading in headings]
    if any(p < 0 for p in offsets) or offsets != sorted(offsets):
        return False
    row = re.compile(r"^\|\s*" + re.escape(task.run_id) + r"\s*\|", re.M)
    for start, end in zip(offsets[:-1], offsets[1:]):
        segment = data[start:end]
        if start == offsets[5]:
            # Stop before the S5 per-case table; the main table has 6 metrics.
            segment = segment.split("### per-case")[0]
            matches = [line for line in segment.splitlines() if row.match(line)
                       and len(line.split("|")) == 9]
        else:
            matches = row.findall(segment)
        if len(matches) != 1:
            return False
    return True


def verify_archive(task):
    if not task.archive.is_file():
        return False
    stamp = (task.archive.stat().st_size, task.archive.stat().st_mtime_ns)
    if ARCHIVE_CACHE.get(task.archive) == stamp:
        return True
    top = task.run_id + "/"
    names = set()
    sizes = {}
    manifest = None
    benchmark_snapshots = []
    with tarfile.open(task.archive, "r|gz") as archive:
        for member in archive:
            if member.name in names:
                raise ValueError("duplicate archive member: " + member.name)
            if member.name != task.run_id and not member.name.startswith(top):
                raise ValueError("unsafe archive member: " + member.name)
            if member.issym() or member.islnk() or not (member.isfile() or member.isdir()):
                raise ValueError("unsafe archive member type: " + member.name)
            if member.name == task.run_id and not member.isdir():
                raise ValueError("top-level entry is not a directory")
            parts = Path(member.name).parts
            if ".." in parts or any(part in ("datasets", "pretrained", ".aws", ".codex", ".codex_research") for part in parts):
                raise ValueError("excluded archive path: " + member.name)
            if member.name.lower().endswith(WEIGHT_SUFFIXES):
                raise ValueError("weight in archive: " + member.name)
            if Path(member.name).name == "WEIGHTS.md":
                raise ValueError("obsolete weight index in archive")
            names.add(member.name)
            if member.isfile():
                content = archive.extractfile(member)
                size = 0
                keep = (member.name == top + "MANIFEST.json" or
                        member.name.endswith("/benchmark_level1-5.md"))
                chunks = [] if keep else None
                for chunk in iter(lambda: content.read(1024 * 1024), b""):
                    size += len(chunk)
                    if chunks is not None:
                        chunks.append(chunk)
                sizes[member.name] = size
                if chunks is not None:
                    collected = b"".join(chunks)
                    if member.name == top + "MANIFEST.json":
                        manifest = json.loads(collected)
                    elif member.name.endswith("/benchmark_level1-5.md"):
                        benchmark_snapshots.append(collected.decode())
    required = {"README.md", "MANIFEST.json",
                "research_decisions.json", "codex_conversations.json"}
    for suffix in required:
        if top + suffix not in names:
            raise ValueError("missing " + suffix)
    if len(benchmark_snapshots) != 1 or not benchmark_complete(task, benchmark_snapshots[0]):
        raise ValueError("missing or incomplete benchmark snapshot")
    if (not manifest or not manifest.get("files") or
            manifest.get("run", manifest.get("run_id")) != task.run_id or
            ("run" in manifest and "run_id" in manifest and
             manifest["run"] != manifest["run_id"])):
        raise ValueError("invalid package manifest")
    for record in (manifest or {}).get("files", []):
        name = top + record["path"]
        if name not in sizes:
            raise ValueError("manifest entry missing: " + name)
        size = record.get("bytes", record.get("size", record.get("size_bytes")))
        if sizes[name] != size:
            raise ValueError("manifest entry mismatch: " + name)
    ARCHIVE_CACHE[task.archive] = stamp
    return True


def prepare_prompt(task, kind):
    template_name = ("post_run_s1_s5_prompt_template.md" if kind == "eval"
                     else "post_run_package_prompt_template.md")
    template = ROOT / "dir" / template_name
    if not template.is_file():
        raise FileNotFoundError(str(template))
    content = template.read_text()
    replacements = dict(zip(PLACEHOLDERS, (str(task.task), task.run_id, str(ROOT), str(task.manifest))))
    for key, value in replacements.items():
        content = content.replace(key, value)
    if any(key in content for key in PLACEHOLDERS):
        raise ValueError("unfilled prompt placeholder")
    intro = f"# This run: {task.run_id}\n\nTask file: `{task.task}`.\n\n"
    destination = ROOT / "dir" / f"post_run_{task.run_id}{'_package' if kind == 'package' else ''}.md"
    expected = intro + content
    if destination.exists() and destination.read_text() != expected:
        # Existing hand-prepared prompts are valid for earlier work; do not overwrite.
        if kind == "eval" and task.run_id in {"MA0-run1", "MA0-run2", "MA0-run3", "MA1-run1", "MA1-run2", "MA1-run3", "SA0-run1"}:
            return destination
        raise ValueError("existing prepared prompt differs: " + str(destination))
    if not destination.exists():
        destination.write_text(expected)
    return destination


def start_session(name, args):
    if has_session(name):
        raise ValueError("session already exists: " + name)
    result = command(["tmux", "new-session", "-d", "-s", name, "-c", str(ROOT),
                      " ".join(shlex.quote(str(arg)) for arg in args)])
    if result.returncode or not has_session(name):
        raise RuntimeError((result.stderr or result.stdout or "tmux did not start")[:500])


def workspace_jobs(task):
    username = os.environ.get("USER")
    if not username:
        raise RuntimeError("USER is unset; cannot check PBS jobs before cleanup")
    listing = command(["qstat", "-u", username, "-w"])
    if listing.returncode:
        raise RuntimeError("qstat failed before cleanup: " + listing.stderr.strip()[:300])
    matches = []
    for job_id in re.findall(r"^\d+\.[A-Za-z0-9_.-]+", listing.stdout, re.M):
        detail = command(["qstat", "-f", job_id])
        if detail.returncode:
            continue  # The job ended between the list and detail queries.
        unfolded = re.sub(r"\n[ \t]+", "", detail.stdout)
        if str(task.workspace) in unfolded:
            matches.append(job_id)
    return matches


def cleanup_workspace(task):
    if not task.workspace.exists():
        return
    if task.workspace.is_symlink() or task.workspace.parent != ROOT:
        raise ValueError("unsafe cleanup path: " + str(task.workspace))
    if not verify_archive(task) or not benchmark_complete(task):
        raise ValueError("package or benchmark incomplete; cleanup refused")
    sessions = [name for name in (task.session, task.session + "-eval", task.session + "-pkg")
                if has_session(name)]
    for name in sessions:
        if not session_idle(name):
            raise ValueError("session is still active: " + name)
        attached = command(["tmux", "display-message", "-p", "-t", name, "#{session_attached}"])
        if attached.returncode or attached.stdout.strip() != "0":
            raise ValueError("session is attached or unreadable: " + name)
    jobs = workspace_jobs(task)
    if jobs:
        raise ValueError("PBS jobs still reference workspace: " + ", ".join(jobs))
    for name in sessions:
        result = command(["tmux", "kill-session", "-t", "=" + name])
        if result.returncode:
            raise RuntimeError("could not close finished session: " + name)
    # A frozen model may have intentionally read-only directories. The archive
    # is verified and no process uses this workspace, so make only directories
    # owner-writable before removing the tree. Do not follow dataset symlinks.
    for directory, _, _ in os.walk(str(task.workspace), topdown=True, followlinks=False):
        mode = stat.S_IMODE(os.stat(directory).st_mode)
        if not mode & stat.S_IWUSR:
            os.chmod(directory, mode | stat.S_IWUSR | stat.S_IXUSR)
    shutil.rmtree(str(task.workspace))
    event(task.run_id, "workspace_deleted", task.workspace.name)


def classify(task):
    sessions = {kind: has_session(task.session + suffix)
                for kind, suffix in (("research", ""), ("eval", "-eval"), ("package", "-pkg"))}
    if task.archive.is_file():
        if benchmark_complete(task):
            try:
                if verify_archive(task):
                    return "packaged", sessions, ""
            except Exception as error:
                return "blocked", sessions, "invalid archive: " + str(error)
        return "blocked", sessions, "archive exists without six benchmark results"
    if sessions["package"]:
        return ("evaluated" if session_idle(task.session + "-pkg") else "packaging"), sessions, ""
    if benchmark_complete(task):
        if sessions["eval"] and not session_idle(task.session + "-eval"):
            return "evaluating", sessions, ""
        return "evaluated", sessions, ""
    if sessions["eval"]:
        return ("blocked" if session_idle(task.session + "-eval") else "evaluating"), sessions, \
               ("evaluation ended without six benchmark rows" if session_idle(task.session + "-eval") else "")
    if task.manifest.is_file():
        if sessions["research"] and not session_idle(task.session):
            return "researching", sessions, ""
        return "research_done", sessions, ""
    if sessions["research"]:
        return ("blocked" if session_idle(task.session) else "researching"), sessions, \
               ("research ended without frozen manifest" if session_idle(task.session) else "")
    return "pending", sessions, ""


def cycle(previous):
    entries = {}
    current = tasks()
    for task in current:
        stage, sessions, detail = classify(task)
        old = previous.get(task.run_id, {})
        if stage == "pending" and old.get("ever_started"):
            stage, detail = "blocked", "research session vanished without frozen manifest"
        if stage == "research_done" and old.get("stage") == "evaluating" and not sessions["eval"]:
            stage, detail = "blocked", "evaluation session vanished without six benchmark rows"
        if stage == "evaluated" and old.get("stage") == "packaging" and not sessions["package"]:
            stage, detail = "blocked", "packaging session vanished without archive"
        if stage == "evaluated" and sessions["package"] and session_idle(task.session + "-pkg"):
            stage, detail = "blocked", "packaging ended without archive"
        if stage == "research_done":
            try:
                verify_manifest(task)
            except Exception as error:
                stage, detail = "blocked", "freeze verification failed: " + str(error)
        entry = {"stage": stage, "detail": detail, "task": str(task.task.relative_to(ROOT)),
                 "workspace": task.workspace.name, "sessions": sessions,
                 "ever_started": old.get("ever_started", False) or sessions["research"],
                 "last_capacity_retry": old.get("last_capacity_retry", 0),
                 "capacity_retries": old.get("capacity_retries", 0)}
        if stage in ("researching", "evaluating", "packaging"):
            suffix = {"researching": "", "evaluating": "-eval", "packaging": "-pkg"}[stage]
            try:
                if session_at_capacity(task.session + suffix):
                    entry["detail"] = "Codex model capacity; automatic retry pending"
                    delay = 300 if entry["capacity_retries"] < 3 else 900
                    if time.time() - entry["last_capacity_retry"] >= delay:
                        request_capacity_retry(task, stage)
                        entry["last_capacity_retry"] = time.time()
                        entry["capacity_retries"] += 1
                        entry["detail"] = "Codex model capacity; retry submitted"
                        event(task.run_id, "capacity_retry", stage)
            except Exception as error:
                entry["detail"] = "capacity retry failed: " + str(error)
        entries[task.run_id] = entry
        if old.get("stage") != stage or (entry["detail"] and old.get("detail") != entry["detail"]):
            event(task.run_id, stage, entry["detail"])

    counts = {stage: sum(e["stage"] == stage for e in entries.values())
              for stage in ("researching", "evaluating", "packaging")}
    for task in current:
        entry = entries[task.run_id]
        try:
            if entry["stage"] == "research_done" and counts["evaluating"] < MAX_EVALUATION:
                prompt = prepare_prompt(task, "eval")
                start_session(task.session + "-eval", [ROOT / "isolation" / "launch_evaluation.sh",
                              "--model", MODEL, task.task, prompt])
                entry["stage"] = "evaluating"
                counts["evaluating"] += 1
                event(task.run_id, "evaluation_started", str(prompt.relative_to(ROOT)))
            elif entry["stage"] == "evaluated" and counts["packaging"] < MAX_PACKAGE:
                verify_manifest(task)
                prompt = prepare_prompt(task, "package")
                start_session(task.session + "-pkg", ["codex", "--no-daemon", "--approve-for-me",
                              "--model", MODEL, prompt.read_text()])
                entry["stage"] = "packaging"
                counts["packaging"] += 1
                event(task.run_id, "packaging_started", str(prompt.relative_to(ROOT)))
            elif entry["stage"] == "pending" and counts["researching"] < MAX_RESEARCH:
                if not (task.workspace / "ThermalBench").is_dir():
                    raise FileNotFoundError("missing clean workspace source: " + str(task.workspace))
                start_session(task.session, [ROOT / "isolation" / "launch_research.sh",
                             "--model", MODEL, task.task])
                entry["stage"] = "researching"
                entry["ever_started"] = True
                counts["researching"] += 1
                event(task.run_id, "research_started", str(task.task.relative_to(ROOT)))
        except Exception as error:
            entry["stage"] = "blocked"
            entry["detail"] = str(error)
            event(task.run_id, "blocked", str(error))

    # Cleanup is deliberately serialized: deleting a large workspace on a
    # shared filesystem can take minutes, while other task sessions keep going.
    for task in current:
        entry = entries[task.run_id]
        if entry["stage"] != "packaged":
            continue
        if not task.workspace.exists():
            entry["cleanup"] = "done"
            continue
        try:
            cleanup_workspace(task)
            entry["cleanup"] = "done"
            break
        except Exception as error:
            entry["cleanup"] = "pending: " + str(error)
            if previous.get(task.run_id, {}).get("cleanup") != entry["cleanup"]:
                event(task.run_id, "cleanup_wait", str(error))
            # One problematic workspace must not block later packaged runs.
            continue

    payload = {"updated_at": now(), "poll_seconds": POLL_SECONDS, "model": MODEL,
               "excluded": ["task_description_multi_agent_level0_4h_3questions.md"],
               "runs": entries}
    temporary = STATUS.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(STATUS)
    return entries


def minutes(value):
    try:
        parts = [int(part) for part in value.split(":")]
    except ValueError:
        return None
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 3:
        return parts[0] * 60 + parts[1] + parts[2] / 60.0
    return None


def hourly_audit(entries, force=False):
    """Perform a deeper, metadata-only management check once per hour."""
    directory = LOCAL / "hourly"
    directory.mkdir(parents=True, exist_ok=True)
    latest = directory / "latest.json"
    previous = json.loads(latest.read_text()) if latest.exists() else {}
    started = time.time()
    if not force and started - previous.get("checked_epoch", 0) < HOURLY_SECONDS:
        return

    alerts = []
    checks = []
    quota_observations = []
    for task in tasks():
        entry = entries[task.run_id]
        stage = entry["stage"]
        if stage == "blocked":
            alerts.append("{} blocked: {}".format(task.run_id, entry.get("detail", "")))
        if stage == "packaged":
            try:
                ARCHIVE_CACHE.pop(task.archive, None)
                if not verify_archive(task) or not benchmark_complete(task):
                    raise ValueError("archive or six benchmark rows missing")
                if task.workspace.exists():
                    alerts.append("{} archived but workspace cleanup pending".format(task.run_id))
                checks.append("{}: archive and benchmark verified".format(task.run_id))
            except Exception as error:
                alerts.append("{} package verification failed: {}".format(task.run_id, error))
        elif stage == "research_done":
            try:
                verify_manifest(task)
                checks.append("{}: frozen manifest verified; waiting for evaluation slot".format(task.run_id))
            except Exception as error:
                alerts.append("{} freeze verification failed: {}".format(task.run_id, error))
        elif stage in ("researching", "evaluating", "packaging"):
            suffix = {"researching": "", "evaluating": "-eval", "packaging": "-pkg"}[stage]
            name = task.session + suffix
            if not has_session(name):
                alerts.append("{} {} session missing".format(task.run_id, stage))
            elif session_at_capacity(name):
                alerts.append("{} Codex model capacity: retry count {}".format(
                    task.run_id, entry.get("capacity_retries", 0)))
            if has_session(name):
                pane = command(["tmux", "capture-pane", "-p", "-t", name, "-S", "-35"]).stdout
                percentages = re.findall(r"weekly limit:\s*(\d+)% left", pane)
                if percentages:
                    quota_observations.append((task.run_id, int(percentages[-1])))
            checks.append("{}: {}".format(task.run_id, stage))

    if quota_observations:
        minimum = min(percent for _, percent in quota_observations)
        if minimum <= 10:
            alerts.append("Codex TUI reports about {}% weekly limit remaining; {} active run(s) show a quota warning".format(
                minimum, len(quota_observations)))

    listing = command(["qstat", "-u", os.environ.get("USER", ""), "-w"])
    if listing.returncode:
        alerts.append("PBS qstat unavailable: " + listing.stderr.strip()[:200])
        pbs_lines = []
    else:
        pbs_lines = [line.strip() for line in listing.stdout.splitlines()
                     if re.match(r"^\s*\d+\.[A-Za-z0-9_.-]+", line)]
        for line in pbs_lines:
            fields = line.split()
            if len(fields) < 5 or fields[-2] != "R":
                continue
            requested, elapsed = minutes(fields[-3]), minutes(fields[-1])
            if requested and elapsed is not None and elapsed >= requested * 0.9:
                alerts.append("PBS job near walltime: {} ({}/{})".format(
                    fields[0], fields[-1], fields[-3]))

    counts = {}
    for entry in entries.values():
        counts[entry["stage"]] = counts.get(entry["stage"], 0) + 1
    timestamp = now()
    report = {
        "checked_at": timestamp,
        "checked_epoch": started,
        "counts": counts,
        "alerts": alerts,
        "checks": checks,
        "pbs_jobs": pbs_lines,
        "excluded": ["task_description_multi_agent_level0_4h_3questions.md"],
    }
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report_file = directory / (stamp + ".md")
    lines = ["# Hourly ThermArena management check", "", "UTC: " + timestamp, "",
             "Run counts: " + ", ".join("{}={}".format(k, counts[k]) for k in sorted(counts)), "",
             "## Attention", ""]
    lines.extend("- " + item for item in alerts) if alerts else lines.append("- None")
    lines.extend(["", "## Verified and active runs", ""])
    lines.extend("- " + item for item in checks)
    lines.extend(["", "## PBS jobs", "", "```text"])
    lines.extend(pbs_lines or ["No listed jobs or qstat unavailable."])
    lines.extend(["```", "", "This audit reads scheduler, session and artifact metadata only; it does not read held-out labels.", ""])
    report_file.write_text("\n".join(lines))
    temporary = latest.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(latest)
    event("supervisor", "hourly_audit", "{}; {} alerts".format(report_file.relative_to(ROOT), len(alerts)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="run one monitoring and launch cycle")
    parser.add_argument("--status", action="store_true", help="print last saved status")
    parser.add_argument("--list", action="store_true", help="show task-to-run mapping")
    parser.add_argument("--audit-now", action="store_true", help="run one immediate hourly audit")
    args = parser.parse_args()
    if args.list:
        for task in tasks():
            print(task.run_id, task.task.relative_to(ROOT), task.workspace.name)
        return
    if args.status:
        print(STATUS.read_text() if STATUS.exists() else "No monitor status yet.")
        return
    LOCAL.mkdir(parents=True, exist_ok=True)
    request = LOCAL / "audit.request"
    with (LOCAL / "monitor.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if args.audit_now:
                request.write_text(now() + "\n")
                print("Hourly audit requested; the running monitor will perform it within one poll.")
                return
            raise SystemExit("auto_pipeline is already running")
        while True:
            try:
                previous = json.loads(STATUS.read_text())["runs"] if STATUS.exists() else {}
                entries = cycle(previous)
                forced = args.audit_now or request.exists()
                hourly_audit(entries, force=forced)
                if forced and request.exists():
                    request.unlink()
            except Exception as error:
                event("supervisor", "error", repr(error))
            if args.once or args.audit_now:
                return
            time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()

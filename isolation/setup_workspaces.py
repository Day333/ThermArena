#!/usr/bin/env python3
"""Create task-local ThermalBench copies from the clean public source.

Existing workspaces and research artifacts are never replaced. SA2's FSU-FNO
source is installed separately with install_fsufno.py.
"""

import argparse
import os
from pathlib import Path
import re
import shutil

from patch_workspace_code import patch


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "ThermalBench"
WORKSPACE_LINE = re.compile(
    r"^- Workspace directory: (workspace_[A-Za-z0-9_-]+)$", re.M
)
COPY_IGNORE = shutil.ignore_patterns(
    ".git", "__pycache__", "datasets", "pretrained", "checkpoints",
    "logs", "results", "eval_outputs", "wandb",
)


def task_workspaces():
    mapping = {}
    for task in sorted((ROOT / "dir").glob("task_description*.md")):
        matches = WORKSPACE_LINE.findall(task.read_text())
        if len(matches) != 1:
            raise RuntimeError("expected one workspace in " + str(task))
        name = matches[0]
        if name in mapping:
            raise RuntimeError("workspace reused by tasks: " + name)
        mapping[name] = task
    if not mapping:
        raise RuntimeError("no task descriptions found")
    return mapping


def setup_one(name):
    workspace = ROOT / name
    if workspace.is_symlink():
        raise RuntimeError("workspace must not be a symlink: " + str(workspace))
    workspace.mkdir(exist_ok=True)
    code = workspace / "ThermalBench"
    if code.is_symlink():
        raise RuntimeError("code copy must not be a symlink: " + str(code))
    if not code.exists():
        shutil.copytree(str(SOURCE), str(code), ignore=COPY_IGNORE)
        print("copied", code)
    elif not code.is_dir():
        raise RuntimeError("not a directory: " + str(code))
    patch(code)
    for item in ("datasets", "pretrained"):
        link = workspace / item
        if not link.exists() and not link.is_symlink():
            link.symlink_to(os.path.relpath(str(ROOT / item), str(workspace)),
                            target_is_directory=True)
    print("ready", name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true",
                        help="list task workspaces without creating them")
    args = parser.parse_args()
    mapping = task_workspaces()
    for name, task in sorted(mapping.items()):
        if args.list:
            print(name, "<-", task.name)
        else:
            if not SOURCE.is_dir():
                raise RuntimeError("missing clean ThermalBench source: " + str(SOURCE))
            setup_one(name)


if __name__ == "__main__":
    main()

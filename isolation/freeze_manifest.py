#!/usr/bin/env python3
"""Record and verify selected model files before held-out evaluation."""

import argparse
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def allowed(path, workspace):
    path = path.resolve()
    for base in (workspace.resolve(), (ROOT / "pretrained").resolve()):
        try:
            path.relative_to(base)
            return True
        except ValueError:
            pass
    return False


def selected_files(inputs, workspace):
    found = set()
    for item in inputs:
        path = Path(item)
        if not path.is_absolute():
            path = workspace / path
        if not allowed(path, workspace):
            raise ValueError("freeze path outside workspace/pretrained: " + str(path))
        if path.is_symlink():
            raise ValueError("freeze a real file or directory, not a symlink: " + str(path))
        if path.is_file():
            found.add(path.resolve())
        elif path.is_dir():
            for child in path.rglob("*"):
                if child.is_symlink():
                    continue
                if child.is_file():
                    found.add(child.resolve())
        else:
            raise FileNotFoundError(str(path))
    return sorted(found)


def create(workspace, manifest, inputs):
    files = selected_files(inputs, workspace)
    if not files:
        raise ValueError("no files selected")
    manifest = manifest.resolve()
    if manifest in files:
        raise ValueError("manifest cannot include itself")
    try:
        manifest.relative_to(workspace.resolve())
    except ValueError:
        raise ValueError("manifest must be in the workspace")
    records = [{"path": str(path), "size": path.stat().st_size,
                "sha256": sha256(path)} for path in files]
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps({"version": 1, "workspace": str(workspace.resolve()),
                                    "files": records}, indent=2) + "\n")
    print("Frozen", len(records), "files in", manifest)


def verify(manifest):
    data = json.loads(manifest.read_text())
    if data.get("version") != 1 or not data.get("files"):
        raise ValueError("invalid freeze manifest")
    workspace = Path(data["workspace"])
    for record in data["files"]:
        path = Path(record["path"])
        if not allowed(path, workspace) or not path.is_file():
            raise ValueError("missing or disallowed frozen file: " + str(path))
        if path.stat().st_size != record["size"] or sha256(path) != record["sha256"]:
            raise ValueError("frozen file changed: " + str(path))
    print("Verified", len(data["files"]), "frozen files in", manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command")
    freeze = sub.add_parser("create")
    freeze.add_argument("workspace", type=Path)
    freeze.add_argument("manifest", type=Path)
    freeze.add_argument("paths", nargs="+")
    check = sub.add_parser("verify")
    check.add_argument("manifest", type=Path)
    args = parser.parse_args()
    if args.command == "create":
        create(args.workspace, args.manifest, args.paths)
    elif args.command == "verify":
        verify(args.manifest)
    else:
        parser.error("choose create or verify")


if __name__ == "__main__":
    main()

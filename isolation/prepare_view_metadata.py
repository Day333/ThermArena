#!/usr/bin/env python3
"""Refresh the small, safe directory and documentation mounts for research."""

import fcntl
import shutil
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VIEWS = ROOT / "isolation" / "views"


def replace_directory(source, target):
    """Refresh safe files without replacing a directory mounted by live runs.

    Replacing the directory made older Bubblewrap bind mounts return ESTALE on
    network filesystems whenever another research task launched. Keep both the
    directory and unchanged file inodes stable. Files that actually change are
    copied in place for the same reason. Obsolete files are retained until a
    deliberate offline rebuild, so live readers never lose their handles.
    """
    if not target.exists():
        source.rename(target)
        return
    if target.is_symlink() or not target.is_dir():
        raise RuntimeError("unsafe research view directory: " + str(target))
    for item in source.iterdir():
        if not item.is_file() or item.is_symlink():
            raise RuntimeError("unexpected research view entry: " + str(item))
        destination = target / item.name
        if destination.is_symlink() or (destination.exists() and not destination.is_file()):
            raise RuntimeError("unsafe research view file: " + str(destination))
        if destination.exists() and destination.read_bytes() == item.read_bytes():
            continue
        if destination.exists():
            with item.open("rb") as source_stream, destination.open("wb") as target_stream:
                shutil.copyfileobj(source_stream, target_stream)
            shutil.copystat(str(item), str(destination))
        else:
            shutil.copy2(str(item), str(destination))


def prepare():
    VIEWS.mkdir(parents=True, exist_ok=True)
    with (VIEWS / ".metadata.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for mode in ("standard", "sa3"):
            mode_root = VIEWS / mode
            benchmark = mode_root / "benchmark.md"
            if not benchmark.is_file():
                raise RuntimeError("Missing research benchmark view: " + str(benchmark))
            with tempfile.TemporaryDirectory(prefix=".metadata-", dir=str(mode_root)) as temporary:
                temporary = Path(temporary)
                safe_dir = temporary / "dir"
                safe_docs = temporary / "docs"
                safe_dir.mkdir()
                safe_docs.mkdir()
                for task in (ROOT / "dir").glob("task_description*.md"):
                    shutil.copy2(str(task), str(safe_dir / task.name))
                for name in ("server_usage.md", "server_usage.example.md"):
                    source = ROOT / "dir" / name
                    if source.is_file():
                        shutil.copy2(str(source), str(safe_dir / name))
                shutil.copy2(str(benchmark), str(safe_dir / "benchmark_level1-5.md"))
                for source in (ROOT / "ThermalBench" / "docs").iterdir():
                    if source.is_file() and source.name not in ("RESULTS.md", "PAPER_PREVIEW.md"):
                        shutil.copy2(str(source), str(safe_docs / source.name))
                sealed = ROOT / "isolation" / "heldout_results_sealed.md"
                for name in ("RESULTS.md", "PAPER_PREVIEW.md"):
                    shutil.copy2(str(sealed), str(safe_docs / name))
                replace_directory(safe_dir, mode_root / "dir")
                replace_directory(safe_docs, mode_root / "docs")


if __name__ == "__main__":
    prepare()

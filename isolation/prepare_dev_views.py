#!/usr/bin/env python3
"""Build research-only data views without S4/S5 held-out labels.

Run this with the ic-thermbench Python environment. The full benchmark data is
left untouched. The research launcher mounts one of these views over datasets/.
"""

import json
import os
from pathlib import Path
import shutil

import h5py
from prepare_view_metadata import prepare as prepare_view_metadata


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "datasets"
VIEWS = ROOT / "isolation" / "views"
TRAINVAL_S4 = 12000
TOTAL_S4 = 15000
TOTAL_S5 = 5000


def link_or_copy(source, target):
    if target.exists():
        a, b = source.stat(), target.stat()
        if a.st_dev == b.st_dev and a.st_ino == b.st_ino:
            return
        target.unlink()
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(str(source), str(target))
    except OSError:
        shutil.copy2(str(source), str(target))


def masked_output(source, target, visible_count, expected_count):
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    if temporary.exists():
        temporary.unlink()
    shutil.copy2(str(source), str(temporary))
    with h5py.File(str(source), "r") as original, h5py.File(str(temporary), "r+") as view:
        source_data = original["data"]
        view_data = view["data"]
        if source_data.shape != view_data.shape or source_data.shape[0] != expected_count:
            raise RuntimeError("unexpected dataset shape: " + str(source))
        if visible_count < expected_count:
            view_data[visible_count:] = float("nan")
    temporary.replace(target)
    marker = target.parent / ".sealed_test"
    marker.write_text(json.dumps({
        "visible_labels": visible_count,
        "total_samples": expected_count,
        "description": "Held-out labels in this development view are NaN; use the final evaluator.",
    }, indent=2) + "\n")


def make_benchmark_views():
    full = (ROOT / "dir" / "benchmark_level1-5.md").read_text()
    s4 = full.find("## level4(")
    s5 = full.find("## level5(")
    if not (0 < s4 < s5):
        raise RuntimeError("benchmark headings changed; inspect before regenerating views")
    prefix = "# Research reference (held-out results omitted)\n\n"
    (VIEWS / "standard" / "benchmark.md").write_text(prefix + full[:s4])
    (VIEWS / "sa3" / "benchmark.md").write_text(
        prefix + full[:s4] + "\n" + full[s5:]
    )


def main():
    for mode in ("standard", "sa3"):
        for level in (2, 3, 4):
            (VIEWS / mode / "datasets" / f"level{level}_steady").mkdir(parents=True, exist_ok=True)
        (VIEWS / mode / "datasets" / "level5_steady").mkdir(parents=True, exist_ok=True)

    standard = VIEWS / "standard" / "datasets"
    sa3 = VIEWS / "sa3" / "datasets"
    for level in (2, 3, 4):
        name = f"level{level}_steady"
        link_or_copy(SOURCE / name / "input.mat", standard / name / "input.mat")
        masked_output(SOURCE / name / "output.mat",
                      standard / name / "output.mat", TRAINVAL_S4, TOTAL_S4)
        link_or_copy(standard / name / "input.mat", sa3 / name / "input.mat")
        link_or_copy(standard / name / "output.mat", sa3 / name / "output.mat")
        shutil.copy2(str(standard / name / ".sealed_test"),
                     str(sa3 / name / ".sealed_test"))

    link_or_copy(SOURCE / "level5_steady" / "input.mat", standard / "level5_steady" / "input.mat")
    masked_output(SOURCE / "level5_steady" / "output.mat",
                  standard / "level5_steady" / "output.mat", 0, TOTAL_S5)
    link_or_copy(standard / "level5_steady" / "input.mat", sa3 / "level5_steady" / "input.mat")
    link_or_copy(SOURCE / "level5_steady" / "output.mat", sa3 / "level5_steady" / "output.mat")
    for mode_root in (standard, sa3):
        shutil.copy2(str(SOURCE / "README.md"), str(mode_root / "README.md"))
        shutil.copy2(str(SOURCE / "level5_steady" / "manifest.json"),
                     str(mode_root / "level5_steady" / "manifest.json"))

    make_benchmark_views()
    prepare_view_metadata()
    print("Prepared standard and SA3 research views under", VIEWS)


if __name__ == "__main__":
    main()

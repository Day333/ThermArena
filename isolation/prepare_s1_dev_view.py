#!/usr/bin/env python3
"""Add S1 train/validation data to the standard view with test labels sealed."""

import json
import os
from pathlib import Path

import h5py
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "datasets" / "thermal-l1-staging"
TARGET = ROOT / "isolation" / "views" / "standard" / "datasets" / "thermal-l1-staging"
SPECS = (
    ("thermal_steady/IND_8C", 900, 1000),
    ("thermal_transient/HS_SC_refine2", 4000, 5000),
)


def prepare(name, visible, total):
    src = SOURCE / name
    dst = TARGET / name
    dst.mkdir(parents=True, exist_ok=True)
    input_target = dst / "input.mat"
    if not input_target.exists():
        os.link(src / "input.mat", input_target)
    assert os.path.samefile(src / "input.mat", input_target)

    output = dst / "output.mat"
    marker = dst / ".sealed_test"
    if output.exists() and marker.exists():
        with h5py.File(output) as f:
            data = f["data"]
            assert data.shape[0] == total
            assert np.isnan(data[visible]).all()
        print("already prepared", name, flush=True)
        return

    temporary = dst / "output.mat.tmp"
    with h5py.File(src / "output.mat") as original:
        source = original["data"]
        assert source.shape[0] == total and source.dtype == np.dtype("float64")
        mode = "r+" if temporary.exists() else "w"
        with h5py.File(temporary, mode) as view:
            if mode == "w":
                view.create_dataset("data", shape=source.shape, dtype=source.dtype,
                                    chunks=(1,) + source.shape[1:], compression="lzf",
                                    shuffle=True, fillvalue=np.nan)
                view.attrs["copied_visible_samples"] = 0
            target = view["data"]
            assert target.shape == source.shape and np.isnan(target[visible]).all()
            copied = int(view.attrs["copied_visible_samples"])
            assert 0 <= copied <= visible
            for start in range(copied, visible, 16):
                end = min(start + 16, visible)
                target[start:end] = source[start:end]
                view.attrs["copied_visible_samples"] = end
                view.flush()
                if end % 256 == 0 or end == visible:
                    print(name, end, "/", visible, flush=True)
            assert np.array_equal(target[0], source[0])
            assert np.array_equal(target[visible - 1], source[visible - 1])
            assert np.isnan(target[visible]).all()
    os.replace(temporary, output)
    info = {"visible_labels": visible, "total_samples": total,
            "description": "S1 train and validation labels are visible; held-out test labels are NaN."}
    marker_tmp = dst / ".sealed_test.tmp"
    marker_tmp.write_text(json.dumps(info, indent=2) + "\n")
    os.replace(marker_tmp, marker)
    print("sealed", name, flush=True)


if __name__ == "__main__":
    for args in SPECS:
        prepare(*args)

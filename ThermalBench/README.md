# ThermalBench: local research guide

This directory contains the thermal prediction models, data loader, training
entry point, and shared metrics used by this project. Use the copy in the
workspace named by your task description. The top-level copy is a reference.

## Start a research run

From the ThermArena repository root, start the task through
`isolation/launch_research.sh` with its task description path. This mounts the
correct development data view and opens the matching workspace. Compute jobs
must use `isolation/run_in_dev_view.sh` as specified in the task description.

The workspace has `datasets` and `pretrained` links. Inside its
`ThermalBench` directory, the existing Python environment can run a training
command such as:

```bash
cd ThermalBench
python run.py --model UFNO --data level4 --task train --root_path datasets
```

Training in a research workspace uses training and validation data. Complete
validation metrics are used to select and freeze a model. Reserved tests and
cross-dataset scoring belong to the separate final evaluation session after
freezing. Follow the task description for the exact permitted data and steps.

## Data and splits

`datasets/level2_steady`, `level3_steady`, and `level4_steady` each contain
`input.mat` and `output.mat` with 15,000 samples. The first 12,000 are the
training and validation pool; the last 3,000 are reserved tests. In the
research data view, reserved output labels are masked.

`datasets/level5_steady` contains 5,000 structural transfer samples. Its
labels are masked for standard S4 research tasks. SA3 trains and fits on S4 training data, then uses S5 labels to select
among S4-trained models; S4 reserved tests stay masked.

The HDF5 key is `data`. The loader converts inputs to `(B, X, Y, Z, P)` and
targets to `(B, X, Y, Z)`, with `X = Y = 64` and `Z = 1`. The input channel
count depends on the level.

## Code map

- `run.py`: model training and evaluation entry point.
- `data_provider/`: data loading and deterministic splits.
- `exp/`: model training procedures.
- `model/` and `layers/`: architectures and components.
- `utils/metrics.py`: RMSE, MAE, R², MaxAE, peak-temperature error, and
  Top-50 MAE.
- `script/`: example command wrappers.

Model choices include FNO, UFNO, SAUFNO, UNet, DeepONet, and ThermFM-T/B/L.
Use `python run.py --help` for available arguments. Keep outputs, checkpoints,
and caches inside the assigned workspace.

Code and data licensing terms are recorded in `LICENSE`, `LICENSE-DATA`, and
`LICENSES.md`.

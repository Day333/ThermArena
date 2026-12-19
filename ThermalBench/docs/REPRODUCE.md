# Local training and evaluation protocol

Use the task description assigned to the workspace. Run research through
`isolation/launch_research.sh` so data access matches that task's development
view. Use the matching workspace copy of ThermalBench.

## Data splits

S2, S3, and S4 each contain 15,000 samples. The first 10,800 form the
training split, the next 1,200 form validation, and the final 3,000 form the
reserved test. During research, the reserved labels are masked. S5 contains
5,000 structural transfer samples. Standard S4 research cannot see S5 labels.
SA3 trains and fits candidates on S4 training data, checks S4 validation, and
uses S5 labels only to rank and select among S4-trained candidates.

Do not change split membership, fit preprocessing on evaluation labels, or use
reserved test results to choose a model.

## Train in the research workspace

From the workspace's `ThermalBench` directory:

```bash
python run.py --model UFNO --data level4 --task train --root_path datasets
```

Available model names are FNO, UFNO, SAUFNO, UNet, DeepONet, ThermFM-T,
ThermFM-B, and ThermFM-L. Inspect `exp/exp_basic.py` and the relevant model
configuration for each training recipe. Use `python run.py --help` for options.

## Metrics

Use `utils/metrics.py` for RMSE, MAE, R², MaxAE, peak-temperature error,
and Top-50 MAE. Report all six on the permitted validation or selection set.
Record the split name with every result.

After choosing a model, freeze its code, configuration, preprocessing, and
weights with `isolation/freeze_manifest.py`. The separate final evaluator
verifies the manifest, runs the reserved tests, and writes the official
benchmark rows.

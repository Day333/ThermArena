#!/usr/bin/env python3
"""Copy the user-specified FSU-FNO source into SA2 workspaces without .git."""

import argparse
import os
from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parents[1]
COMMIT = "f1ca8e805d8d8f3990fbf6fc2897f561be3eb792"


def replace_once(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise RuntimeError("unexpected upstream source in " + str(path))
    path.write_text(text.replace(old, new))


def patch_for_research(code):
    train = code / "train.py"
    replace_once(train,
        "    m = _evaluate(model, xn(xte), yte, yn, batch_size, device)\n",
        "    m = _evaluate(model, xn(xva), yva, yn, batch_size, device)\n")
    replace_once(train,
        '    m["n_train"] = int(xtr.shape[0]); m["n_test"] = int(xte.shape[0])\n',
        '    m["n_train"] = int(xtr.shape[0]); m["n_val"] = int(xva.shape[0])\n')
    replace_once(train,
        '    json.dump(m, open(os.path.join(out_dir, "test_metrics.json"), "w"), indent=2)\n'
        '    print("[FSU-FNO] test metrics (last epoch):", flush=True)\n',
        '    json.dump(m, open(os.path.join(out_dir, "validation_metrics.json"), "w"), indent=2)\n'
        '    print("[FSU-FNO] validation metrics (last epoch):", flush=True)\n')
    replace_once(train,
        "        mb = _evaluate(model, xn(xte), yte, yn, batch_size, device)\n",
        "        mb = _evaluate(model, xn(xva), yva, yn, batch_size, device)\n")
    replace_once(train,
        '        json.dump(mb, open(os.path.join(out_dir, "test_metrics_best.json"), "w"), indent=2)\n'
        '        print(f"[FSU-FNO] test metrics (best-val, ep{best[\'ep\']}):", flush=True)\n',
        '        json.dump(mb, open(os.path.join(out_dir, "validation_metrics_best.json"), "w"), indent=2)\n'
        '        print(f"[FSU-FNO] validation metrics (best-val, ep{best[\'ep\']}):", flush=True)\n')
    replace_once(train,
        "    x_all, y_all = load_mat_pair(data_dir)\n",
        "    if os.environ.get('THERMAGENT_DATA_VIEW') in ('standard', 'sa3') and 'level5' in os.path.basename(os.path.normpath(data_dir)):\n"
        "        raise RuntimeError('S5 is evaluation-only; do not train on its labels.')\n"
        "    x_all, y_all = load_mat_pair(data_dir)\n")

    test = code / "test.py"
    replace_once(test,
        '    x_all, y_all = load_mat_pair(os.path.join(DATA, f"{args.level}_steady"))\n',
        '    data_dir = os.path.join(DATA, f"{args.level}_steady")\n'
        "    if os.path.isfile(os.path.join(data_dir, '.sealed_test')):\n"
        "        raise RuntimeError('Held-out labels are sealed in the research view.')\n"
        '    x_all, y_all = load_mat_pair(data_dir)\n')

    for name in ("finetune.py", "fewshot_sweep.py"):
        path = code / name
        replace_once(path,
            "def main():\n",
            "def main():\n"
            "    if os.environ.get('THERMAGENT_DATA_VIEW') in ('standard', 'sa3'):\n"
            "        raise RuntimeError('S5 few-shot adaptation is not allowed during research.')\n")
    (code / "UPSTREAM_COMMIT.txt").write_text(
        "https://github.com/Day333/FSU-FNO\n" + COMMIT + "\n"
        "Research workspace changes: train evaluates validation, sealed tests are blocked, S5 adaptation is blocked.\n")
    (code / "data").symlink_to(
        os.path.relpath(str(ROOT / "datasets"), str(code)),
        target_is_directory=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    source = args.source.resolve()
    for suffix in ("", "_run2", "_run3"):
        workspace = ROOT / ("workspace_single_agent_level2" + suffix)
        target = workspace / "FSU-FNO"
        if target.exists():
            raise RuntimeError("target already exists: " + str(target))
        shutil.copytree(str(source), str(target),
                        ignore=shutil.ignore_patterns(".git"))
        patch_for_research(target)
        if (target / ".git").exists():
            raise RuntimeError("unexpected .git in " + str(target))
        print("installed", target)


if __name__ == "__main__":
    main()

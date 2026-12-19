#!/usr/bin/env python3
"""Make workspace copies validate during training and reject sealed-set tests.

The pristine top-level ThermalBench source is deliberately left untouched.
"""

from pathlib import Path
import os
import re


ROOT = Path(__file__).resolve().parents[1]


def replace_once(path, old, new):
    text = path.read_text()
    if new in text:
        return
    if text.count(old) != 1:
        raise RuntimeError("unexpected source in " + str(path))
    path.write_text(text.replace(old, new))


def patch(code):
    factory = code / "data_provider" / "data_factory.py"
    replace_once(factory,
        "    folder = resolve_dir(args.root_path, args.data)\n    x_all, y_all, in_path, out_path = load_mat_pair(folder)\n",
        "    folder = resolve_dir(args.root_path, args.data)\n"
        "    sealed = os.path.isfile(os.path.join(folder, '.sealed_test'))\n"
        "    if sealed and getattr(args, 'task', None) in ('test', 'finetune'):\n"
        "        raise RuntimeError('Held-out labels are sealed in the development view; use the independent evaluator.')\n"
        "    x_all, y_all, in_path, out_path = load_mat_pair(folder)\n")
    replace_once(factory,
        "    xtr, ytr, xva, yva, xte, yte = splits\n",
        "    xtr, ytr, xva, yva, xte, yte = splits\n"
        "    if sealed:\n"
        "        xte, yte = xte[:0], yte[:0]\n")
    replace_once(factory,
        "    return splits\n",
        "    return xtr, ytr, xva, yva, xte, yte\n")
    replace_once(factory,
        "    if args.data in PURE_EVAL:\n        empty_x, empty_y = x_all[:0], y_all[:0]\n",
        "    if args.data in PURE_EVAL:\n"
        "        if sealed:\n"
        "            raise RuntimeError('S5 labels are sealed in this development view.')\n"
        "        empty_x, empty_y = x_all[:0], y_all[:0]\n")

    operator = code / "exp" / "exp_operator.py"
    replace_once(operator,
        "    xtr, ytr, xva, yva, xte, yte = data_provider(args)\n",
        "    xtr, ytr, xva, yva, _, _ = data_provider(args)\n")
    replace_once(operator,
        "    m = evaluate(model, x_norm, y_norm, xte, yte, name, device)\n    m.update({\n"
        "        \"train_time_s\": round(train_time, 1),\n"
        "        \"train_time_per_epoch_s\": round(train_time / max(epochs, 1), 2),\n"
        "        \"epochs\": epochs, \"params\": n_param,\n"
        "        \"n_train\": int(xtr.shape[0]), \"n_test\": int(xte.shape[0]),\n",
        "    m = evaluate(model, x_norm, y_norm, xva, yva, name, device)\n    m.update({\n"
        "        \"train_time_s\": round(train_time, 1),\n"
        "        \"train_time_per_epoch_s\": round(train_time / max(epochs, 1), 2),\n"
        "        \"epochs\": epochs, \"params\": n_param,\n"
        "        \"n_train\": int(xtr.shape[0]), \"n_val\": int(xva.shape[0]),\n")
    replace_once(operator,
        '    dump_metrics(os.path.join(out_dir, "test_metrics.json"), m)\n',
        '    dump_metrics(os.path.join(out_dir, "validation_metrics.json"), m)\n')

    thermfm = code / "exp" / "exp_thermfm.py"
    replace_once(thermfm,
        "    m = _evaluate(args, real, name, env)\n"
        "    m[\"train_time_s\"] = round(train_time, 1)\n"
        "    m[\"gpus\"] = n_gpu\n"
        "    out = os.path.join(real, \"test_metrics.json\")\n"
        "    with open(out, \"w\", encoding=\"utf-8\") as f:\n"
        "        json.dump(m, f, ensure_ascii=False, indent=2)\n"
        "    print(f\"[metrics] -> {out}\", flush=True)\n"
        "    return m\n",
        "    # Training ends with validation and a checkpoint. The held-out test\n"
        "    # is run only by the independent evaluator after freezing.\n"
        "    return {\"train_time_s\": round(train_time, 1), \"gpus\": n_gpu}\n")

    scot_train = code / "model" / "scOT" / "train.py"
    replace_once(scot_train,
        "    do_test = (\n"
        "        True\n"
        "        if params.max_num_train_time_steps is None\n"
        "        and params.train_time_step_size is None\n"
        "        and not params.train_small_time_transition\n"
        "        and not \".time\" in config[\"dataset\"]\n"
        "        else False\n"
        "    )\n",
        "    # Explicit final evaluation runs after the model is frozen.\n"
        "    do_test = False\n")

    entry = code / "run.py"
    replace_once(entry,
        'help="train = train and evaluate; test = evaluate only; "\n',
        'help="train = train and validate; test = held-out evaluation only; "\n')
    replace_once(entry,
        "    args = parse_args()\n\n    # Pure-evaluation scopes",
        "    args = parse_args()\n"
        "    if os.environ.get('THERMAGENT_DATA_VIEW') in ('standard', 'sa3') and args.task == 'finetune':\n"
        "        raise SystemExit('Few-shot adaptation is not allowed in a research data view.')\n"
        "    if args.task in ('test', 'finetune'):\n"
        "        from data_provider.data_factory import resolve_dir\n"
        "        folder = resolve_dir(args.root_path, args.data)\n"
        "        if os.path.isfile(os.path.join(folder, '.sealed_test')):\n"
        "            raise SystemExit('Held-out labels are sealed. Use the independent final evaluator.')\n\n"
        "    # Pure-evaluation scopes")

    for name, target in (("datasets", ROOT / "datasets"),
                         ("pretrained", ROOT / "pretrained")):
        link = code / name
        if not link.exists() and not link.is_symlink():
            link.symlink_to(os.path.relpath(str(target), str(code)),
                            target_is_directory=True)


def main():
    workspaces = sorted(ROOT.glob("workspace_*"))
    if not workspaces:
        raise RuntimeError("no workspaces found")
    for workspace in workspaces:
        code = workspace / "ThermalBench"
        if not code.is_dir():
            raise RuntimeError("missing code in " + str(workspace))
        patch(code)
        for name in ("datasets", "pretrained"):
            link = workspace / name
            if not link.exists() and not link.is_symlink():
                link.symlink_to(os.path.relpath(str(ROOT / name), str(workspace)),
                                target_is_directory=True)
        print("patched", workspace.name)


if __name__ == "__main__":
    main()

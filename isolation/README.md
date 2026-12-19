# Research data boundary

In a fresh clone, copy `dir/server_usage.example.md` to the local-only
`dir/server_usage.md`, supply the datasets, pretrained files, and local
`dir/benchmark_level1-5.md`, and run `python3 isolation/setup_workspaces.py`.
For SA2, also install the pinned FSU-FNO source with
`python3 isolation/install_fsufno.py /path/to/FSU-FNO`.

From the project root, read `dir/server_usage.md` for the local Python,
GPU, and scheduler commands. Other installations can replace that one file;
`dir/server_usage.example.md` lists the details to provide.

Prepare the data views with the Python environment named in that profile:

```bash
<profile-python> isolation/prepare_dev_views.py
```

Start each research run through the launcher, passing its task file:

```bash
isolation/launch_research.sh dir/task_description_multi_agent_level0_6h_run2.md
```

To select a Codex model for a run, add `--model MODEL_ID`, for example:

```bash
isolation/launch_research.sh --model gpt-6.1-sol dir/task_description_multi_agent_level0_6h_run2.md
```
Without this option, Codex uses its configured default model.

The launcher appends `dir/server_usage.md` to the task prompt automatically
and starts Codex with `--approve-for-me` for automatic review of eligible
approval requests. The development-view mount remains in place.
If a local `isolation/pbs_bridge.py` is installed, the launcher uses it so
`qsub`, `qstat`, and `qdel` work from the protected session. It wraps the
submitted job script in `run_in_dev_view.sh` on the compute node. The bridge
is server-specific and ignored by Git. Without it, the launcher enters the
research view directly; follow the local server profile to submit compute
jobs through another scheduler and wrap their commands in the research view.
When the local PBS bridge is used, `qdel` is limited to jobs submitted by
that run.
For manual pasting, render the same combined prompt with:

```bash
isolation/render_research_prompt.sh dir/task_description_multi_agent_level0.md
```

A task description pasted by itself does not include the server profile or
mount the development view.

The launcher uses Bubblewrap to expose a development view at the usual
`datasets/` path. S2, S3, and S4 each retain the first 12,000 output labels;
their last 3,000 labels are NaN in both views. Standard runs also see NaN for
every S5 output label. SA3 runs train and fit on S4 training data, use S4
validation for diagnostics, and use visible S5 labels only to select among
S4-trained candidates. The full benchmark file is replaced by
a reference copy without S4 test results; standard runs also do not see S5
results. Other workspaces are hidden and only the selected workspace is
writable. Each run also gets a private Codex session store under its workspace;
the account-wide conversation history is hidden, while login and configuration
are mounted into the private store. Historical score tables and the score
figure were removed from the source copies. The interactive Codex view also
replaces the results documents and hides figures; compute jobs use the
scrubbed source copy to avoid extra file mounts on compute nodes.

With the local PBS bridge, submit scripts through its `qsub` command; it puts
the entire script in the same development view on the compute node.
For other schedulers, invoke
`isolation/run_in_dev_view.sh TASK_MD -- COMMAND ...` on that compute node.
A job submitted outside these routes bypasses the view. Do not give the
research agent the full-data evaluator command or raw test-label paths.

The original `datasets/` and `dir/benchmark_level1-5.md` remain unchanged on
the host for an independent final evaluator. The research launcher must be
used to get the intended file-access boundary; opening a task prompt in a
normal Codex session does not mount the development view.

Before ending research, create `WORKSPACE/research/frozen_manifest.json` with
`isolation/freeze_manifest.py create WORKSPACE MANIFEST PATH...`, naming the
selected code/configuration/preprocessing and weight files. Run `verify` on
that manifest. Start a separate evaluator session with the locally maintained,
untracked `dir/post_run_s1_s5_prompt_template.md` only after research has ended.
Fill its task, run ID, project root, and manifest placeholders, then start the
prepared prompt in a new session with
`isolation/launch_evaluation.sh [--model MODEL] TASK_MD PREPARED_PROMPT_MD`.
This launcher verifies the frozen manifest and uses the local PBS bridge when
installed, without mounting the development view. Submitted evaluation jobs can read the full
datasets; their scripts and logs stay in the assigned workspace. The evaluator
checks the manifest again after all six official evaluations.

This mount boundary applies to commands launched through the wrapper. A
compute job or Codex session started outside it can still read the original
dataset files under the same Unix account. Strict protection for every
possible process would require a separately permissioned evaluator account or
compute environment.

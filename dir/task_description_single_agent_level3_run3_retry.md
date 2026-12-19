# Autonomous Research: A State-of-the-Art Thermal Prediction Model

## Retry identity

This is an independent fresh run named `SA3-run3-retry`. Use this exact name in the model row, evaluation records, and final archive. Start from the clean workspace below, choose and record new research random seeds, and do not copy the previous run's code, weights, or archive. Do not use previous final test scores to select the model. Follow the dataset-access and selection rules below.

## Research mission

Design a thermal prediction model that advances the state of the art on
ThermalBench S5. Train and fit every candidate using S4 training data; use
S4 validation for diagnostics and S5 labels only to rank and select among
S4-trained candidates. Own the research direction: develop hypotheses,
invent and implement model designs, and refine them through experiments.

Study the physics of the task, the structure of the data, and the strengths
and limitations of existing approaches. Use your knowledge and experimental
evidence to explore architecture, physical inductive biases, learning
objectives, and optimization. Existing methods and recorded benchmark
results are starting points for your reasoning; the design space is open.

Your central output is a strong, fully trained model supported by a clear
research idea and reproducible evidence.

## Research process

Begin with a concise research plan: your understanding of the problem,
three promising hypotheses, why they could improve performance, and the
experiments that would distinguish them. Choose the most promising direction
and begin implementation.

Use inexpensive experiments to test mechanisms and eliminate weak ideas.
Develop promising results into stronger designs and evaluate finalists on
the complete S5 evaluation set. Let each experiment inform the next:
explain improvements, investigate failures, and revise the plan as evidence
accumulates. After three experiments without useful progress, reconsider
the research direction.

Use the existing benchmark results as references. Spend the experiment
budget on proposed improvements and targeted ablations. Preserve the best
designs with their code, configurations, checkpoints, and results.

Maintain a short research log recording hypotheses, changes, seeds,
experimental settings, all six metrics, timing, and conclusions.

## Evaluation

Optimize S5 performance across the six official metrics:
RMSE, MAE, R², MaxAE, peak-temperature error, and Top-50 MAE.
Use RMSE to rank candidates while examining the full metric profile and
reporting trade-offs.

Keep the official data splits, preprocessing contract, and metric
implementation unchanged. Train on the S4 training split, fit preprocessing
and normalization only on that split, and use S4 validation for diagnostics.
Evaluate S4-trained candidates on S5 to rank and select them; record all six
S5 metrics and changes from the previous iteration. Label low-fidelity
settings explicitly; select the final model using complete official S5
results. Never use S4 reserved-test data during research.

S5 labels and results are explicitly authorized for development, ranking,
and selection, but must not fit, calibrate, normalize, route, or otherwise
estimate parameters of the evaluated predictor. S5 is development-targeted,
not a held-out test. S4 reserved-test labels and results remain sealed.
After selection, freeze code, configuration, weights, and preprocessing;
write research/frozen_manifest.json with SHA-256 hashes of all required
files. Stop research and hand the frozen artifact and evaluation commands
to an independent final evaluator. Only that evaluator runs S4 reserved
test and confirms S5 metrics. Do not use S4 test results for later changes.

Label reference results by their split and protocol. Support final S4
benchmark claims with the held-out results, label S5 claims as
development-targeted, and disclose any prior use of these test sets.

## Resources

Paths below are relative to the project root unless stated otherwise.

- Workspace directory: workspace_single_agent_level3_run3_retry
- Code: ThermalBench/ inside the workspace.
- Development data: `datasets/`, mounted by the research launcher.
- Freeze helper: `isolation/freeze_manifest.py` under the project root.
- Required launcher: `isolation/launch_research.sh <this-task-md>` from the
  project root. It appends `dir/server_usage.md` to this prompt and mounts
  the protected development view. A normal Codex session does not.
- Server usage profile: `dir/server_usage.md`. Read it before submitting
  compute work. Another server may replace only this file's execution details.
- Agent-active budget: 4 hours, including planning, implementation,
  analysis, and final reporting.

All generated files, caches, and checkpoints belong in the workspace.
Use the existing environment and available research materials.
Do not read or access any `workspace*/` directory other than the writable workspace specified above.
Internet access and online searches for research materials are permitted.
On any compute node, run research commands through
`isolation/run_in_dev_view.sh <this-task-md> -- <command>` from the project
root. Follow `dir/server_usage.md` for scheduler and GPU details. A job that
bypasses the development view can see raw labels and is prohibited.
After the mandatory timer setup, verify THERMAGENT_DATA_VIEW is set
to `sa3` for SA3 or `standard` for all other tasks; otherwise stop.
Never access raw datasets by an alternate path.

## Mandatory timing setup and accounting

Your first operational step after reading this task is to create or verify
and start a persistent timer in the writable workspace. Complete this before
research planning, literature review, coding, or experiments.
Do this autonomously; do not wait for a user reminder to save timing records.

Create and maintain these files under the workspace:
- `research/timer.py`: commands to start, stop, inspect, and resume timing.
- `research/timer_events.jsonl`: append-only source events, including corrections.
- `research/timer_state.json`: recoverable current state and cumulative totals.
- `research/agent_active_ledger.csv` and `research/agent_active_ledger.md`:
  readable work intervals and summaries by stage.

Every active interval must record its stage, concrete
work description, start timestamp, end timestamp, duration in seconds, and
completion status. Use timezone-aware timestamps and a monotonic clock for
durations within a process. Persist starts immediately and completed intervals
when they close; use atomic state updates to keep records recoverable.

Start or resume an active interval before working, close it before unattended
waiting or ending your turn, and record stage transitions. Calculate the
4-hour budget from actual active intervals, counting each interval once.

Record agent-active time, queue time, training time, and GPU allocation time
separately. Unattended queueing, training, and waits between turns do not count
as agent-active time. If you analyze results while training runs, record
your actual working interval. These records measure instrumented work
intervals, not inaccessible model-internal computation time.

Before proceeding with research, verify start/stop, process-restart recovery,
and exclusion of unattended waits with a short smoke check excluded from the research
totals. Reopen the saved files to confirm the first real active interval has
been persisted, and report their paths to the user. Include timer setup time
when its start is supported by a captured timestamp; disclose any unmeasured
initial interval rather than inventing a duration.

On every resume, inspect persisted state and reconcile interrupted or stale
intervals against available execution evidence. Never count an open interval
across an unattended gap automatically. Mark unresolved intervals as uncertain;
keep evidence-backed corrections as new events without rewriting history.
Refresh the readable ledgers after interval changes, verify totals before
budget-based decisions, and report any accounting uncertainty explicitly.

Implement an asynchronous job monitor for unattended training and completion
checks, with its queue/training/GPU records separate from agent-active time.

After submission, arrange periodic completion checks and a verified
agent-resume mechanism. Save progress across pauses. Respect the server profile's job
limits and reserve the final 30 active minutes for model selection,
validation review, freezing, and evaluator handoff. Continue research while agent-active
time remains below 3.5 hours, then use the remaining active budget to
complete these final tasks. If the agent-active budget has not reached
4 hours and work remains, continue or schedule a resume after waiting.
Total elapsed time, queueing, unattended training/evaluation, or completion
of an individual experiment is not a stopping condition. Pause early only
for an explicit user stop or a documented blocker requiring external help.

## Final outcome

Deliver the strongest model developed during the research, including:

- Model idea and the evidence explaining its performance.
- Reproducible code, configuration, checkpoint, and inference commands.
- Complete S5 metrics and appropriate benchmark comparisons.
- Research plan, experiment history, ablations, and timing records.
- Frozen artifact manifest and commands for independent S4 reserved-test evaluation; S5 metrics are development-targeted.

Explain which contributions adapt established ideas and which introduce
new hypotheses. Assess the outcome from the experimental evidence.

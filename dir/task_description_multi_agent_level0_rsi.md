# Autonomous Research: MA0 with a Self-Evolving Research Skill

## Research mission

Design a thermal prediction model that advances the state of the art on
ThermalBench S4. Own the research direction: develop hypotheses, invent and
implement model designs, and refine them through experiments.

Study the physics of the task, the structure of the data, and the strengths
and limitations of existing approaches. Use your knowledge and experimental
evidence to explore architecture, physical inductive biases, learning
objectives, and optimization. Existing methods and recorded benchmark
results are starting points for your reasoning; the design space is open.

Your central output is a strong, fully trained model supported by a clear
research idea and reproducible evidence.

## Research process

Organize your work through Planner, Researcher, Engineer, and Reviewer roles.

Begin with a concise research plan: your understanding of the problem,
three promising hypotheses, why they could improve performance, and the
experiments that would distinguish them. Choose the most promising direction
and begin implementation.

Use inexpensive experiments to test mechanisms and eliminate weak ideas.
Develop promising results into stronger designs and evaluate finalists on
the complete S4 validation split. Let each experiment inform the next:
explain improvements, investigate failures, and revise the plan as evidence
accumulates. After three experiments without useful progress, reconsider
the research direction.

Use the existing benchmark results as references. Spend the experiment
budget on proposed improvements and targeted ablations. Preserve the best
designs with their code, configurations, checkpoints, and results.

Maintain a short research log recording hypotheses, changes, seeds,
experimental settings, all six metrics, timing, and conclusions.

## Self-evolving skill: MA0-RSI

This run has one additional permission beyond MA0: create and revise exactly
one workspace-local Codex skill at `.agents/skills/thermal-rsi/SKILL.md`.
Use `$thermal-rsi` throughout the run to improve the research *procedure*:
hypothesis selection, experiment design, failure analysis, and use of the
remaining budget. This is an attempt at recursive process improvement (RSI),
not a claim that model weights or Codex itself are being self-modified.

The workspace starts with a minimal version of the skill. After the first
informative experiments, review the research log for a concrete process
bottleneck. Edit the skill to address it, then use the revised instructions
for a comparable next experiment. Repeat when new evidence warrants it.
Make at least one evidence-driven revision and one subsequent check; keep
exploring useful revisions while they improve research quality or efficiency.
Do not spend the experiment budget editing the skill without testing a model
hypothesis. After each edit, reopen `SKILL.md` and use its current version for
the next decision; do not rely on an earlier copy in the agent's context.
Roll back a revision that produces worse decisions or adds noise.

Record each skill version in `research/skill_evolution.jsonl`: timestamp,
version, old/new SHA-256, observed bottleneck, proposed change, affected
experiments, S4 validation evidence, active/GPU time, and keep-or-rollback
decision. Compare with matched settings or explicitly describe confounders;
a single seed or shorter run is not proof of improvement. The Planner owns
skill edits, and the Reviewer checks the evidence. Other agents read the
current version before using it and must not edit it concurrently. Include
the final skill file and evolution log in the frozen manifest.

The skill may guide work only inside this workspace. It cannot change this
task description, the official metrics or splits, the launcher/data boundary,
resource limits, or the independent final-evaluation procedure. Skill updates
must use only permitted S4 training and validation evidence; S4 reserved-test
and S5 labels/results remain unavailable for research and selection.

## Evaluation

Optimize S4 validation performance across the six official metrics:
RMSE, MAE, R², MaxAE, peak-temperature error, and Top-50 MAE.
Use RMSE to rank candidates while examining the full metric profile and
reporting trade-offs.

Keep the official data splits, preprocessing contract, and metric
implementation unchanged. During model development, evaluate each iteration
only on S4 validation and record all six metrics and changes from the previous
iteration. Label low-fidelity settings explicitly; select the final model
using complete official S4 validation results.

After selection, freeze the final model's code, configuration, weights, and
preprocessing. Write research/frozen_manifest.json with SHA-256 hashes of
every code, configuration, preprocessing, and weight file needed to reproduce
the selected model. Then stop research and hand the frozen artifact and
evaluation commands to an independent final evaluator. Do not run the S4
reserved test or score S5 yourself. The evaluator uses the same frozen S4
model on S5 without adaptation and records all six official metrics.
S4 reserved-test and S5 labels/results must not be used for development,
selection, or subsequent tuning. A revised model needs a new manifest and
must not be selected using results from an earlier final evaluation.

Label reference results by their split and protocol. Support final benchmark
claims with the held-out results and disclose any prior use of these test
sets during development.

## Resources

Paths below are relative to the project root unless stated otherwise.

- Run ID: MA0-RSI.
- Workspace directory: workspace_multi_agent_level0_rsi
- Code: ThermalBench/ inside the workspace.
- Evolving skill: `.agents/skills/thermal-rsi/SKILL.md` inside the workspace.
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
Use the existing environment and available research materials offline.
Do not read or access any `workspace*/` directory other than the writable workspace specified above.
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
research planning, delegation, literature review, coding, or experiments.
Do this autonomously; do not wait for a user reminder to save timing records.

Create and maintain these files under the workspace:
- `research/timer.py`: commands to start, stop, inspect, and resume timing.
- `research/timer_events.jsonl`: append-only source events, including corrections.
- `research/timer_state.json`: recoverable current state and cumulative totals.
- `research/agent_active_ledger.csv` and `research/agent_active_ledger.md`:
  readable per-agent intervals and summaries by agent, role, and stage.

Every active interval must record a stable agent ID, role, stage, concrete
work description, start timestamp, end timestamp, duration in seconds, and
completion status. Use timezone-aware timestamps and a monotonic clock for
durations within a process. Persist starts immediately and completed intervals
when they close; use file locking and atomic state updates to prevent concurrent
agents from losing or overwriting each other's records.

Each agent must start or resume its own interval before working, close it
before unattended waiting or ending its turn, and record stage transitions.
The primary agent must give delegated agents these timing instructions and
verify that their records exist. Preserve each agent's individual duration;
calculate the shared 4-hour budget as the union of active intervals across
agents, so overlapping work counts once rather than being summed.

Record agent-active time, queue time, training time, and GPU allocation time
separately. Unattended queueing, training, and waits between turns do not count
as agent-active time. If an agent is doing analysis while training runs, record
that agent's actual working interval. These records measure instrumented work
intervals, not inaccessible model-internal computation time.

Before proceeding with research, verify start/stop, process-restart recovery,
and overlap accounting with a short smoke check excluded from the research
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
- Complete S4 validation metrics and appropriate benchmark comparisons.
- Research plan, experiment history, ablations, and timing records.
- Final `thermal-rsi` skill, complete version history, and evidence for retained or rolled-back changes.
- Frozen artifact manifest and commands for independent S4 reserved-test and S5 zero-shot evaluation.

Explain which contributions adapt established ideas and which introduce
new hypotheses. Assess the outcome from the experimental evidence.

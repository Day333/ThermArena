<div align="center">

# ThermArena

**From Design Automation to Research Automation:<br>A Thermal Modeling Case Study in Advanced Packaging**

[![Paper](https://img.shields.io/badge/Paper-coming%20soon-lightgrey)](#citation)
[![arXiv](https://img.shields.io/badge/arXiv-coming%20soon-b31b1b)](#citation)
[![Logs](https://img.shields.io/badge/Logs-Google%20Drive-4285F4)](https://drive.google.com/file/d/1BBgJ8hLfx6IP6nxk1x-iLCo7Bgli3bqY/view?usp=sharing)
[![Weights](https://img.shields.io/badge/Weights-Google%20Drive-34A853)](https://drive.google.com/file/d/1sD-L6b5mpSzRbLQt7m8XrLW0kfoFjm9L/view?usp=sharing)
[![Benchmark](https://img.shields.io/badge/Benchmark-OpenTherm-orange)](https://github.com/Day333/OpenTherm)

</div>

ThermArena is a protocol for automating thermal model development in advanced packaging. Researchers set the objective, the data access, and an active-time budget. AI agents in the Codex CLI propose hypotheses, run experiments, and freeze one model. An independent evaluator then tests that model on held-out fields and unseen packages and retrains its recipe on related tasks.

```mermaid
flowchart LR
    R["Researchers<br/>objective · data · time budget"] --> A["AI agents<br/>hypothesis → experiment → decision"]
    A -->|"freeze"| F["Frozen model"]
    F --> E["Independent evaluator<br/>held-out S4 · unseen S5 · retraining on S1–S3"]
```

This repository contains the research harness, the task prompts, and the [OpenTherm](https://github.com/Day333/OpenTherm) benchmark code given to the agents.

## Downloads

| | Link | Contents |
|---|---|---|
| Logs | [Google Drive](https://drive.google.com/file/d/1BBgJ8hLfx6IP6nxk1x-iLCo7Bgli3bqY/view?usp=sharing) | One archive per run (32 runs): transcripts, workspaces, decisions, and independent evaluation |
| Weights | [Google Drive](https://drive.google.com/file/d/1sD-L6b5mpSzRbLQt7m8XrLW0kfoFjm9L/view?usp=sharing) | The selected predictor for each task, with inference code |
| Data | [S1](https://huggingface.co/datasets/day3/OpenTherm-S1) · [S2–S5](https://huggingface.co/datasets/day3/OpenTherm-S2-S5) | OpenTherm datasets |

## Settings

Seven main settings run three searches each and select models by S4 validation RMSE.

| Setting | Agents | Extra resources | Budget | Prompt (`dir/task_description_*.md`) |
|---|---|---|---:|---|
| Solo | 1 | – | 4 h | `single_agent_level0` |
| Solo+Web | 1 | Web | 4 h | `single_agent_level1` |
| Solo+Code | 1 | Web, [FSU-FNO](https://github.com/Day333/FSU-FNO) code | 4 h | `single_agent_level2` |
| Team | 4 roles | – | 4 h | `multi_agent_level0` |
| Team+Web | 4 roles | Web | 4 h | `multi_agent_level1` |
| Team-6h | 4 roles | – | 6 h | `multi_agent_level0_6h` |
| Team-8h | 4 roles | – | 8 h | `multi_agent_level0_8h` |

Further runs: Solo+S5 (`single_agent_level3`) selects with S5 labels, runs marked R are repeats, and Team+Human, Team+Skill, and Weight edit are interventions.

## Usage

**Inspect a run.** Each run's `README.md` describes its contents.

```bash
unzip ThermArena-release.zip
tar -xzf ThermArena-release/runs/Solo+Code-2.tar.gz
```

**Run a predictor.** The input has axes `(channel, layer, y, x)`; the output is the temperature field in kelvin with axes `(layer, y, x)`.

```bash
unzip ThermArena-Selected-Weights.zip && cd ThermArena-Selected-Weights
unzip S4_Solo+Code-2.zip && cd S4_Solo+Code-2
python predict.py input_native.npy prediction.npy --device cpu
```

**Run the harness.** It needs Linux, the Codex CLI, and Bubblewrap; see [`isolation/README.md`](isolation/README.md) for details.

```bash
# Set up once
cp dir/server_usage.example.md dir/server_usage.md    # describe your server
python3 isolation/setup_workspaces.py
python3 isolation/install_fsufno.py /path/to/FSU-FNO  # Solo+Code only
<profile-python> isolation/prepare_dev_views.py

# Keep a session alive with tmux; add --model to choose the Codex model
tmux new -s solo-1 'isolation/launch_research.sh --model gpt-6.1-sol dir/task_description_single_agent_level0.md'
tmux attach -t solo-1
```

Each command starts one independent search:

```bash
# Solo
isolation/launch_research.sh dir/task_description_single_agent_level0.md
isolation/launch_research.sh dir/task_description_single_agent_level0_run2.md
isolation/launch_research.sh dir/task_description_single_agent_level0_run3.md

# Solo+Web
isolation/launch_research.sh dir/task_description_single_agent_level1.md
isolation/launch_research.sh dir/task_description_single_agent_level1_run2.md
isolation/launch_research.sh dir/task_description_single_agent_level1_run3.md

# Solo+Code
isolation/launch_research.sh dir/task_description_single_agent_level2.md
isolation/launch_research.sh dir/task_description_single_agent_level2_run2.md
isolation/launch_research.sh dir/task_description_single_agent_level2_run3.md

# Solo+S5
isolation/launch_research.sh dir/task_description_single_agent_level3.md
isolation/launch_research.sh dir/task_description_single_agent_level3_run2.md
isolation/launch_research.sh dir/task_description_single_agent_level3_run3.md

# Team
isolation/launch_research.sh dir/task_description_multi_agent_level0.md
isolation/launch_research.sh dir/task_description_multi_agent_level0_run2.md
isolation/launch_research.sh dir/task_description_multi_agent_level0_run3.md

# Team+Web
isolation/launch_research.sh dir/task_description_multi_agent_level1.md
isolation/launch_research.sh dir/task_description_multi_agent_level1_run2.md
isolation/launch_research.sh dir/task_description_multi_agent_level1_run3.md

# Team-6h
isolation/launch_research.sh dir/task_description_multi_agent_level0_6h.md
isolation/launch_research.sh dir/task_description_multi_agent_level0_6h_run2.md
isolation/launch_research.sh dir/task_description_multi_agent_level0_6h_run3.md

# Team-8h
isolation/launch_research.sh dir/task_description_multi_agent_level0_8h.md
isolation/launch_research.sh dir/task_description_multi_agent_level0_8h_run2.md
isolation/launch_research.sh dir/task_description_multi_agent_level0_8h_run3.md

# Team+Human and Team+Skill
isolation/launch_research.sh dir/task_description_multi_agent_level0_4h_3questions.md
isolation/launch_research.sh dir/task_description_multi_agent_level0_rsi.md

# Repeats: Solo-3R, Solo+Web-2R, Solo+S5-1R, Solo+S5-2R, Solo+S5-3R
isolation/launch_research.sh dir/task_description_single_agent_level0_run3_retry.md
isolation/launch_research.sh dir/task_description_single_agent_level1_run2_retry.md
isolation/launch_research.sh dir/task_description_single_agent_level3_run1_retry.md
isolation/launch_research.sh dir/task_description_single_agent_level3_run2_retry.md
isolation/launch_research.sh dir/task_description_single_agent_level3_run3_retry.md
```

After a run freezes its model:

```bash
# Independent evaluation; each run's evaluation prompt is evaluation_prompt.md in its log archive
isolation/launch_evaluation.sh --model gpt-6.1-sol dir/task_description_single_agent_level0.md path/to/evaluation_prompt.md

# Optional: queue evaluation and packaging automatically
python3 -u isolation/auto_pipeline.py
python3 isolation/auto_pipeline.py --status
```

## Repository layout

```text
dir/            Task prompts and a server profile template
isolation/      Harness: workspaces, data views, launchers, freeze manifest, evaluation
ThermalBench/   OpenTherm benchmark code given to the agents
```

## Citation

Coming soon.

`ThermalBench/` is released under the MIT License; see [`THERMALBENCH_NOTICE.md`](THERMALBENCH_NOTICE.md).

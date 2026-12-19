# Server usage profile: <server name>

Copy this file to `dir/server_usage.md` and replace its contents for your
server. The research launcher appends `server_usage.md` to every task prompt.
Keep task objectives, data splits, research time limits, and final-evaluation
rules in the task prompt; this file supplies only execution details.

## Environment and allocation

- Project root or shared filesystem path: <path>.
- Python executable or environment activation: <command/path>.
- Available GPU type, memory, and maximum concurrent GPUs per run: <details>.
- Where GPU work may run: <login node or compute node policy>.
- Research data-view launcher requirement: make `bwrap` available on every
  node running research commands, or adapt the launcher before running jobs.

## Submit a GPU job

Describe the scheduler or direct GPU allocation command, including queue or
partition, CPU/GPU/memory request, walltime, output log path, and how to pass
the assigned task file. For schedulers without the PBS bridge, invoke:

```bash
<project-root>/isolation/run_in_dev_view.sh <task-md> -- <python-or-command> ...
```

This preserves the development data view on compute nodes. If your scheduler
needs an environment module, container, or working-directory setup, put the
exact commands here. Describe checkpointing and resubmission limits.

If this installation has a local `isolation/pbs_bridge.py`, the research
launcher uses it to run PBS commands outside the login-node data view and to
wrap submitted jobs in `run_in_dev_view.sh` on the compute node. That bridge
is server-specific and is not part of the public repository. Without it,
use your scheduler's ordinary submission command and wrap the job command
in `run_in_dev_view.sh` on the compute node. Keep job scripts and logs in the
assigned workspace.

## Monitor and stop jobs

Document status, log inspection, cancellation, and any queue-wait procedure.

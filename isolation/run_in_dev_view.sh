#!/usr/bin/env bash
set -euo pipefail

usage='Usage: isolation/run_in_dev_view.sh /absolute/path/to/task_description.md -- command [args...]'
if [[ $# -lt 3 || "$2" != -- ]]; then
  echo "$usage" >&2
  exit 2
fi

task_file=$(realpath "$1")
shift 2
project=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
case "$task_file" in
  "$project"/dir/task_description*.md) ;;
  *) echo "Task file must be a task_description*.md under $project/dir" >&2; exit 2 ;;
esac

workspace=$(python3 - "$task_file" "$project" <<'PY'
import pathlib,re,sys
text=pathlib.Path(sys.argv[1]).read_text()
root=pathlib.Path(sys.argv[2]).resolve()
matches=re.findall(r'^- Workspace directory: (workspace_[A-Za-z0-9_-]+)$',text,re.M)
if len(matches)!=1:raise SystemExit('Expected exactly one workspace directory')
workspace=(root/matches[0]).resolve()
if workspace.parent!=root:raise SystemExit('Workspace must be directly under project root')
print(workspace)
PY
)
[[ -d "$workspace/ThermalBench" ]] || { echo "Missing ThermalBench in $workspace" >&2; exit 2; }

mode=standard
if [[ $(basename "$task_file") == task_description_single_agent_level3* ]]; then
  mode=sa3
fi
view="$project/isolation/views/$mode"

# A PBS bridge job already encloses its whole script in this view. Some older
# job templates call this wrapper again; keep those calls inside the same view.
if [[ "${THERMAGENT_DATA_VIEW:-}" == "$mode" && "${THERMAGENT_VIEW_TASK:-}" == "$task_file" ]] &&
   mountpoint -q "$project/isolation/views"; then
  cd "$workspace"
  exec "$@"
fi

[[ -f "$view/datasets/level4_steady/.sealed_test" && -f "$view/dir/benchmark_level1-5.md" && -d "$view/docs" ]] || {
  echo "Development view missing; run isolation/prepare_dev_views.py first" >&2
  exit 2
}

mkdir -p "$workspace/.cache" "$workspace/tmp"
private_codex_home="$workspace/.codex_research"
mkdir -p "$private_codex_home"
codex_session=false
if [[ "${1##*/}" == codex ]]; then
  codex_session=true
fi
mount_args=(
  --die-with-parent --unshare-pid
  --ro-bind / /
  --dev-bind /dev /dev
  --proc /proc
  --tmpfs /tmp
  # Keep a writable mount skeleton under the otherwise read-only root bind.
  # Only task code, protected data, and the assigned workspace are exposed.
  --tmpfs "$project"
  --ro-bind "$project/isolation" "$project/isolation"
  --ro-bind "$project/ThermalBench" "$project/ThermalBench"
  --ro-bind "$project/pretrained" "$project/pretrained"
  --ro-bind "$view/datasets" "$project/datasets"
  --ro-bind "$view/dir" "$project/dir"
  --tmpfs "$project/isolation/views"
  --bind "$workspace" "$workspace"
)

# Give this run its own Codex history. Mount only login/config files from the
# account-wide store, then hide that store so old conversations are unavailable.
codex_store="$HOME/.codex"
if [[ "$codex_session" == true && -d "$codex_store" ]]; then
  if command -v codex >/dev/null 2>&1; then
    codex_binary=$(readlink -f "$(command -v codex)")
    codex_host="$(dirname "$codex_binary")/codex-code-mode-host"
    mkdir -p "$private_codex_home/bin"
    touch "$private_codex_home/bin/codex"
    mount_args+=(--ro-bind "$codex_binary" "$private_codex_home/bin/codex")
    # Keep Codex's matching, digest-checked sandbox helper beside its binary.
    codex_bwrap="$(dirname "$codex_binary")/../codex-resources/bwrap"
    if [[ -x "$codex_bwrap" ]]; then
      mkdir -p "$private_codex_home/bin/codex-resources"
      touch "$private_codex_home/bin/codex-resources/bwrap"
      mount_args+=(--ro-bind "$codex_bwrap" "$private_codex_home/bin/codex-resources/bwrap")
    fi
    if [[ -x "$codex_host" ]]; then
      touch "$private_codex_home/bin/codex-code-mode-host"
      mount_args+=(--ro-bind "$codex_host" "$private_codex_home/bin/codex-code-mode-host")
    fi
  fi
  for name in auth.json config.toml; do
    if [[ -f "$codex_store/$name" ]]; then
      touch "$private_codex_home/$name"
      mount_args+=(--ro-bind "$codex_store/$name" "$private_codex_home/$name")
    fi
  done
  mount_args+=(--tmpfs "$codex_store")
fi

# Interactive Codex sees only scrubbed docs and no figures. Compute jobs use
# the already-scrubbed source copy and avoid extra mounts on compute nodes.
if [[ "$codex_session" == true ]]; then
  for code_root in "$project/ThermalBench" "$workspace/ThermalBench"; do
    mount_args+=(--ro-bind "$view/docs" "$code_root/docs")
    mount_args+=(--tmpfs "$code_root/assets")
  done
fi

# Other runs are not part of this run's research evidence.
for other in "$project"/workspace_*; do
  if [[ -d "$other" && "$other" != "$workspace" ]]; then
    mount_args+=(--tmpfs "$other")
  fi
done

path_prefix="$private_codex_home/bin"
bridge_env=()
if [[ -n "${THERMAGENT_PBS_BRIDGE_DIR:-}" ]]; then
  bridge_dir=$(realpath "$THERMAGENT_PBS_BRIDGE_DIR")
  [[ "$bridge_dir" == "$workspace"/.pbs_bridge/run-* && -d "$bridge_dir/requests" ]] || {
    echo 'Invalid PBS bridge directory' >&2
    exit 2
  }
  for pbs_command in qsub qstat qdel; do
    pbs_binary=$(command -v "$pbs_command") || {
      echo "Missing PBS command: $pbs_command" >&2
      exit 2
    }
    mount_args+=(--ro-bind "$project/isolation/pbs_bridge.py" "$(readlink -f "$pbs_binary")")
  done
  path_prefix="$bridge_dir/bin:$path_prefix"
  bridge_env=(--setenv THERMAGENT_PBS_BRIDGE_DIR "$bridge_dir")
fi

exec bwrap "${mount_args[@]}" \
  "${bridge_env[@]}" \
  --setenv THERMAGENT_DATA_VIEW "$mode" \
  --setenv THERMAGENT_VIEW_TASK "$task_file" \
  --setenv CODEX_HOME "$private_codex_home" \
  --setenv PATH "$path_prefix:$PATH" \
  --setenv FSU_DATA "$project/datasets" \
  --setenv XDG_CACHE_HOME "$workspace/.cache" \
  --setenv TMPDIR "$workspace/tmp" \
  --chdir "$workspace" -- "$@"

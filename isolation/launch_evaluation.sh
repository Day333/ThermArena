#!/usr/bin/env bash
set -euo pipefail

usage='Usage: isolation/launch_evaluation.sh [--model MODEL] TASK_MD PREPARED_PROMPT_MD'
model=''
positional=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help)
      echo "$usage"
      exit 0
      ;;
    -m|--model)
      if [[ $# -lt 2 || -z "$2" || "$2" == -* ]]; then
        echo "Missing model name after $1" >&2
        exit 2
      fi
      model=$2
      shift 2
      ;;
    -*)
      echo "Unknown option: $1" >&2
      exit 2
      ;;
    *)
      positional+=("$1")
      shift
      ;;
  esac
done
if [[ ${#positional[@]} -ne 2 ]]; then
  echo "$usage" >&2
  exit 2
fi

project=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
task_file=$(realpath "${positional[0]}")
prompt_file=$(realpath "${positional[1]}")
[[ -f "$task_file" ]] || { echo "Missing task file: $task_file" >&2; exit 2; }
[[ -f "$prompt_file" ]] || { echo "Missing prepared prompt: $prompt_file" >&2; exit 2; }
if grep -Eq '<(TASK_MD|RUN_ID|PROJECT_ROOT|MANIFEST_PATH)>' "$prompt_file"; then
  echo "Unfilled placeholder in $prompt_file" >&2
  exit 2
fi

codex_args=(--no-daemon --approve-for-me)
if [[ -n "$model" ]]; then
  codex_args+=(--model "$model")
fi
prompt=$(cat "$prompt_file")
if [[ -f "$project/isolation/pbs_bridge.py" ]]; then
  exec python3 "$project/isolation/pbs_bridge.py" --full-data "$task_file" -- \
    codex "${codex_args[@]}" "$prompt"
fi
workspace=$(python3 - "$task_file" "$project" <<'PY'
import pathlib,re,sys
task=pathlib.Path(sys.argv[1])
project=pathlib.Path(sys.argv[2]).resolve()
if task.parent!=project/'dir' or not task.name.startswith('task_description'):
    raise SystemExit('Task file must be a task_description*.md under dir')
matches=re.findall(r'^- Workspace directory: (workspace_[A-Za-z0-9_-]+)$',task.read_text(),re.M)
if len(matches)!=1:
    raise SystemExit('Expected exactly one workspace directory')
workspace=(project/matches[0]).resolve()
if workspace.parent!=project or not (workspace/'ThermalBench').is_dir():
    raise SystemExit('Invalid or missing task workspace')
print(workspace)
PY
)
python3 "$project/isolation/freeze_manifest.py" verify "$workspace/research/frozen_manifest.json"
exec codex "${codex_args[@]}" "$prompt"

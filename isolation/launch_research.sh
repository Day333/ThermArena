#!/usr/bin/env bash
set -euo pipefail

usage='Usage: isolation/launch_research.sh [--model MODEL] /absolute/path/to/task_description.md'
model=''
task_arg=''
while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help)
      echo "$usage"
      exit 0
      ;;
    -m|--model)
      if [[ $# -lt 2 || -z "$2" || "$2" == -* ]]; then
        echo "Missing model name after $1" >&2
        echo "$usage" >&2
        exit 2
      fi
      model=$2
      shift 2
      ;;
    -*)
      echo "Unknown option: $1" >&2
      echo "$usage" >&2
      exit 2
      ;;
    *)
      if [[ -n "$task_arg" ]]; then
        echo "$usage" >&2
        exit 2
      fi
      task_arg=$1
      shift
      ;;
  esac
done
if [[ -z "$task_arg" ]]; then
  echo "$usage" >&2
  exit 2
fi

task_file=$(realpath "$task_arg")
project=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
prompt=$("$project/isolation/render_research_prompt.sh" "$task_file")
python3 "$project/isolation/prepare_view_metadata.py"
codex_args=(--no-daemon --approve-for-me)
if [[ -n "$model" ]]; then
  codex_args+=(--model "$model")
fi
if [[ -f "$project/isolation/pbs_bridge.py" ]]; then
  exec python3 "$project/isolation/pbs_bridge.py" "$task_file" -- \
    codex "${codex_args[@]}" "$prompt"
fi
exec "$project/isolation/run_in_dev_view.sh" "$task_file" -- \
  codex "${codex_args[@]}" "$prompt"

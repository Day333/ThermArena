#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo 'Usage: isolation/render_research_prompt.sh dir/task_description*.md' >&2
  exit 2
fi

task_file=$(realpath "$1")
project=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
case "$task_file" in
  "$project"/dir/task_description*.md) ;;
  *) echo "Task file must be under $project/dir" >&2; exit 2 ;;
esac

profile="$project/dir/server_usage.md"
[[ -f "$profile" ]] || { echo "Missing server profile: $profile" >&2; exit 2; }

cat "$task_file"
printf '\n\n---\n\n# Server-specific execution profile\n\n'
cat "$profile"

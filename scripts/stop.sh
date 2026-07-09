#!/usr/bin/env bash
# 停 dev.sh 起的两个进程。
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"

for n in backend frontend; do
  f="$ROOT/scripts/.pids/$n.pid"
  if [ -f "$f" ]; then
    pid="$(cat "$f")"
    if kill -0 "$pid" 2>/dev/null; then
      echo "[$n] stopping pid=$pid"
      kill "$pid" || true
      sleep 0.5
      kill -9 "$pid" 2>/dev/null || true
    fi
    rm -f "$f"
  fi
done
echo "stopped"

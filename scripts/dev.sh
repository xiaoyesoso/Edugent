#!/usr/bin/env bash
# 一键起后端 (FastAPI :8000) + 前端 (Vite :5173)。
# 后端日志 → /tmp/classmind-backend.log；前端日志 → /tmp/classmind-frontend.log。
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"

mkdir -p "$ROOT/scripts/.pids"

# 后端
if [ -f "$ROOT/scripts/.pids/backend.pid" ] && kill -0 "$(cat "$ROOT/scripts/.pids/backend.pid")" 2>/dev/null; then
  echo "[backend] already running, pid=$(cat "$ROOT/scripts/.pids/backend.pid")"
else
  echo "[backend] starting ..."
  # 5.1 脚手架阶段：默认启用 web fake 模式（demo + 5.5/5.6 新增 6 端点都走 fake）。
  # 任务 5.5 接入真实 demo + 真实业务后，把下面这一行注释掉。
  export CLASSMIND_WEB_FAKE=1
  nohup /Users/souljoy/miniconda3/bin/python -m uvicorn classmind.web.main:app \
        --host 0.0.0.0 --port 8000 --reload \
        > /tmp/classmind-backend.log 2>&1 &
  echo $! > "$ROOT/scripts/.pids/backend.pid"
  echo "[backend] pid=$(cat "$ROOT/scripts/.pids/backend.pid") log=/tmp/classmind-backend.log"
fi

# 前端
if [ -f "$ROOT/scripts/.pids/frontend.pid" ] && kill -0 "$(cat "$ROOT/scripts/.pids/frontend.pid")" 2>/dev/null; then
  echo "[frontend] already running, pid=$(cat "$ROOT/scripts/.pids/frontend.pid")"
else
  echo "[frontend] starting ..."
  cd "$ROOT/web"
  nohup /Users/souljoy/miniconda3/bin/npm run dev -- --host 0.0.0.0 --port 5173 \
        > /tmp/classmind-frontend.log 2>&1 &
  echo $! > "$ROOT/scripts/.pids/frontend.pid"
  echo "[frontend] pid=$(cat "$ROOT/scripts/.pids/frontend.pid") log=/tmp/classmind-frontend.log"
fi

echo
echo "后端  http://localhost:8000  (docs: /docs, openapi: /openapi.json)"
echo "前端  http://localhost:5173"
echo "停止: scripts/stop.sh"

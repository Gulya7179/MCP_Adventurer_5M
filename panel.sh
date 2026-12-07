#!/bin/bash
# Запуск локальной веб-панели AD5M.
# Панель слушает только 127.0.0.1 — снаружи машины недоступна.
set -euo pipefail

cd "$(dirname "$0")"

PORT="${1:-8777}"

echo "Панель: http://127.0.0.1:${PORT}/"
echo "Остановка: Ctrl+C"
echo

exec .venv/bin/python ffp panel --port "$PORT"

#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_fix_recent
sudo systemctl stop adops || true
cp "$SRC/base.py" "$APP/app/collectors/"
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/tasks.py" "$APP/app/services/"
cp "$SRC/index.html" "$APP/app/templates/"
cp "$SRC/app.js" "$APP/app/static/"
cd "$APP"
.venv/bin/python -c "from app.db import init_db; init_db(); print('db_ok')"
PYTHONPATH="$APP" .venv/bin/python /tmp/_cleanup_baedal.py
sudo systemctl start adops
sleep 2
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
echo DEPLOY_FIX_RECENT_OK

#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_marketing_cal
sudo systemctl stop adops || true
cp "$SRC/db.py" "$APP/app/"
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/tasks.py" "$APP/app/services/"
cp "$SRC/index.html" "$APP/app/templates/"
cp "$SRC/app.js" "$APP/app/static/"
cp "$SRC/style.css" "$APP/app/static/"
cd "$APP"
.venv/bin/python -c "from app.db import init_db; from app.services.tasks import ensure_marketing_schedule_seed, calendar_month; init_db(); ensure_marketing_schedule_seed(); c=calendar_month(); print('events', len(c['events']))"
sudo systemctl start adops
sleep 2
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
echo DEPLOY_MARKETING_CAL_OK

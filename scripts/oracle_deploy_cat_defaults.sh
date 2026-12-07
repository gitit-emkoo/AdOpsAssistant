#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_cat_defaults
sudo systemctl stop adops || true
cp "$SRC/categories.py" "$APP/app/services/"
cp "$SRC/tasks.py" "$APP/app/services/"
cp "$SRC/chat.py" "$APP/app/services/"
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/index.html" "$APP/app/templates/"
cp "$SRC/app.js" "$APP/app/static/"
cp "$SRC/style.css" "$APP/app/static/"
cd "$APP"
.venv/bin/python -c "from app.db import init_db; init_db(); from app.services.categories import ensure_default_categories; print(ensure_default_categories(user_id=1)[:6]); print('db_ok')"
sudo systemctl start adops
sleep 2
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
echo DEPLOY_CAT_DEFAULTS_OK

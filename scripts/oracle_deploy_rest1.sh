#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_rest1
sudo systemctl stop adops || true
cp "$SRC/db.py" "$APP/app/"
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/auth.py" "$APP/app/services/"
cp "$SRC/auth_tokens.py" "$APP/app/services/"
cp "$SRC/email_brand.py" "$APP/app/services/"
cp "$SRC/csrf.py" "$APP/app/services/"
cp "$SRC/report.py" "$APP/app/services/"
cp "$SRC/_rail.html" "$APP/app/templates/"
cp "$SRC/index.html" "$APP/app/templates/"
cp "$SRC/auth.html" "$APP/app/templates/"
cp "$SRC/forgot_password.html" "$APP/app/templates/"
cp "$SRC/reset_password.html" "$APP/app/templates/"
cp "$SRC/reports.html" "$APP/app/templates/"
cp "$SRC/connections.html" "$APP/app/templates/"
cp "$SRC/app.js" "$APP/app/static/"
cp "$SRC/style.css" "$APP/app/static/"
cp "$SRC/send_daily_report.py" "$APP/scripts/"
cp "$SRC/send_monthly_report.py" "$APP/scripts/"
cp "$SRC/backup_sqlite.py" "$APP/scripts/"
cd "$APP"
.venv/bin/python -c "from app.db import init_db; init_db(); print('db_ok')"
sudo systemctl start adops
sleep 2
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
curl -s -o /dev/null -w "forgot_%{http_code}\n" http://127.0.0.1:8000/forgot-password
echo DEPLOY_REST1_OK

#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_notify
sudo systemctl stop adops || true
cp "$SRC/notify.js" "$APP/app/static/"
cp "$SRC/app.js" "$APP/app/static/"
cp "$SRC/style.css" "$APP/app/static/"
cp "$SRC/_notify_modal.html" "$APP/app/templates/"
cp "$SRC/index.html" "$APP/app/templates/"
cp "$SRC/reports.html" "$APP/app/templates/"
cp "$SRC/connections.html" "$APP/app/templates/"
cp "$SRC/auth.html" "$APP/app/templates/"
cp "$SRC/forgot_password.html" "$APP/app/templates/"
cp "$SRC/reset_password.html" "$APP/app/templates/"
sudo systemctl start adops
sleep 2
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
curl -s -o /dev/null -w "reports_%{http_code}\n" http://127.0.0.1:8000/reports
grep -c notify-modal "$APP/app/templates/_notify_modal.html"
grep -c showNotify "$APP/app/static/notify.js"
echo DEPLOY_NOTIFY_OK

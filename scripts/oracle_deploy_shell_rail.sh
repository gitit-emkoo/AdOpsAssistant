#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_shell
sudo systemctl stop adops || true
cp "$SRC/main.py" "$APP/app/" 2>/dev/null || true
cp "$SRC/_rail.html" "$APP/app/templates/"
cp "$SRC/_team_modal.html" "$APP/app/templates/"
cp "$SRC/_sticky_mobile.html" "$APP/app/templates/"
cp "$SRC/_topchrome.html" "$APP/app/templates/" 2>/dev/null || true
cp "$SRC/index.html" "$APP/app/templates/"
cp "$SRC/reports.html" "$APP/app/templates/"
cp "$SRC/connections.html" "$APP/app/templates/"
cp "$SRC/ads_library.html" "$APP/app/templates/"
cp "$SRC/account.html" "$APP/app/templates/"
cp "$SRC/style.css" "$APP/app/static/"
cp "$SRC/shell.js" "$APP/app/static/"
cp "$SRC/app.js" "$APP/app/static/"
sudo systemctl start adops
sleep 3
systemctl is-active adops
curl -s -o /dev/null -w "home_%{http_code}\n" http://127.0.0.1:8000/
curl -s -o /dev/null -w "reports_%{http_code}\n" http://127.0.0.1:8000/reports
test -f "$APP/app/static/shell.js" && echo shell_js_ok
grep -c railCollapseBtn "$APP/app/templates/_rail.html"
echo DEPLOY_SHELL_RAIL_OK

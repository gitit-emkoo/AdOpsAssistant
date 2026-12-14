#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_net_guard

mkdir -p "$APP/app/templates" "$APP/app/static/errors" "$APP/app/static"
cp "$SRC/_network_guard.html" "$APP/app/templates/"
cp "$SRC/_favicon.html" "$APP/app/templates/"
cp "$SRC/_notify_modal.html" "$APP/app/templates/"
cp "$SRC/shell.js" "$APP/app/static/"
cp "$SRC/app.js" "$APP/app/static/"
cp "$SRC/offline.html" "$APP/app/static/errors/"
cp "$SRC/502.html" "$APP/app/static/errors/502.html" 2>/dev/null || true

sudo mkdir -p /var/www/adpulse-errors
sudo cp "$SRC/offline.html" /var/www/adpulse-errors/offline.html
sudo chmod 644 /var/www/adpulse-errors/offline.html

sudo systemctl restart adops
sleep 5
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
grep -c networkErrorOverlay "$APP/app/templates/_network_guard.html"
grep -c showNetworkError "$APP/app/static/shell.js"
echo DEPLOY_NETWORK_GUARD_OK

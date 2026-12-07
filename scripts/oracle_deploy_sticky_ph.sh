#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_sticky_ph
sudo systemctl stop adops || true
cp "$SRC/stickies.py" "$APP/app/services/"
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/index.html" "$APP/app/templates/"
cp "$SRC/app.js" "$APP/app/static/"
cp "$SRC/style.css" "$APP/app/static/"
sudo systemctl start adops
sleep 2
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
echo DEPLOY_STICKY_PH_OK

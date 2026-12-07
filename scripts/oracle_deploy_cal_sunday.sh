#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_cal_sunday
sudo systemctl stop adops || true
cp "$SRC/tasks.py" "$APP/app/services/"
cp "$SRC/index.html" "$APP/app/templates/"
sudo systemctl start adops
sleep 2
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
echo DEPLOY_CAL_SUNDAY_OK

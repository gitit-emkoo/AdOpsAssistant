#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_conn_tabs
sudo systemctl stop adops || true
cp "$SRC/connections.html" "$APP/app/templates/"
cp "$SRC/style.css" "$APP/app/static/"
sudo systemctl start adops
sleep 3
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
curl -s -o /dev/null -w "connections_%{http_code}\n" http://127.0.0.1:8000/connections
grep -c conn-index "$APP/app/templates/connections.html"
echo DEPLOY_CONN_TABS_OK

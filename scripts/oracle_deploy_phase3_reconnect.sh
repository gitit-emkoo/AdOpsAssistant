#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_p3
sudo systemctl stop adops || true
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/google_ads.py" "$APP/app/collectors/"
cp "$SRC/connections.py" "$APP/app/services/"
cp "$SRC/active_ads.py" "$APP/app/services/"
cp "$SRC/onboarding.py" "$APP/app/services/"
cp "$SRC/integrations.py" "$APP/app/services/"
cp "$SRC/_topchrome.html" "$APP/app/templates/"
cp "$SRC/connections.html" "$APP/app/templates/"
cp "$SRC/index.html" "$APP/app/templates/"
cp "$SRC/reports.html" "$APP/app/templates/"
cp "$SRC/public-launch-phases.md" "$APP/docs/"
sudo systemctl start adops
sleep 3
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
curl -s -o /dev/null -w "connections_%{http_code}\n" http://127.0.0.1:8000/connections
echo DEPLOY_PHASE3_RECONNECT_OK

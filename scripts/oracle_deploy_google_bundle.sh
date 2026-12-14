#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_google_bundle

mkdir -p "$APP/app/services" "$APP/app/templates" "$APP/app/static"
cp "$SRC/oauth.py" "$APP/app/services/"
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/connections.html" "$APP/app/templates/"
cp "$SRC/style.css" "$APP/app/static/"

sudo systemctl restart adops
sleep 5
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
grep -c google_bundle_authorize_url "$APP/app/services/oauth.py"
grep -c googleConnectMode "$APP/app/templates/connections.html"
echo DEPLOY_GOOGLE_BUNDLE_OK

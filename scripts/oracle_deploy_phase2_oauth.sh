#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_phase2
sudo systemctl stop adops || true
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/support.html" "$APP/app/templates/"
cp "$SRC/legal.html" "$APP/app/templates/"
cp "$SRC/auth.html" "$APP/app/templates/"
cp "$SRC/_rail.html" "$APP/app/templates/"
cp "$SRC/connections.html" "$APP/app/templates/"
mkdir -p "$APP/docs" "$APP/scripts"
cp "$SRC/public-launch-phases.md" "$APP/docs/"
cp "$SRC/phase2-google-oauth.md" "$APP/docs/"
cp "$SRC/print_oauth_verification_pack.py" "$APP/scripts/"
sudo systemctl start adops
sleep 2
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
curl -s -o /dev/null -w "support_%{http_code}\n" http://127.0.0.1:8000/support
curl -s -o /dev/null -w "privacy_%{http_code}\n" http://127.0.0.1:8000/privacy
"$APP/.venv/bin/python" "$APP/scripts/print_oauth_verification_pack.py"
echo DEPLOY_PHASE2_OK

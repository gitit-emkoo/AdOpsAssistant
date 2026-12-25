#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_landing
sudo systemctl stop adops || true
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/config.py" "$APP/app/"
cp "$SRC/legal_docs.py" "$APP/app/services/"
cp "$SRC/landing.html" "$APP/app/templates/"
cp "$SRC/auth.html" "$APP/app/templates/"
cp "$SRC/_rail.html" "$APP/app/templates/"
cp "$SRC/landing.css" "$APP/app/static/"
cp "$SRC/landing.js" "$APP/app/static/"
cp "$SRC/landing-hero-ecg.js" "$APP/app/static/"
cp "$SRC/style.css" "$APP/app/static/"
mkdir -p "$APP/docs"
cp "$SRC/public-launch-phases.md" "$APP/docs/" 2>/dev/null || true
cp "$SRC/phase2-google-oauth.md" "$APP/docs/" 2>/dev/null || true

if grep -q '^APP_NAME=' "$APP/.env" 2>/dev/null; then
  sed -i 's/^APP_NAME=.*/APP_NAME=AdPulse/' "$APP/.env"
else
  echo 'APP_NAME=AdPulse' >> "$APP/.env"
fi
if grep -q '^APP_TAGLINE=' "$APP/.env" 2>/dev/null; then
  sed -i 's/^APP_TAGLINE=.*/APP_TAGLINE=AI Assistant/' "$APP/.env"
else
  echo 'APP_TAGLINE=AI Assistant' >> "$APP/.env"
fi

sudo systemctl start adops
sleep 3
systemctl is-active adops
curl -s -o /dev/null -w "home_%{http_code}\n" http://127.0.0.1:8000/
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
curl -s http://127.0.0.1:8000/ | grep -c 'AdPulse'
echo DEPLOY_LANDING_OK

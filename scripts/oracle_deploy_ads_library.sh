#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_ads_library
sudo systemctl stop adops || true
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/_rail.html" "$APP/app/templates/"
cp "$SRC/ads_library.html" "$APP/app/templates/"
cp "$SRC/ads_library.js" "$APP/app/static/"
cp "$SRC/style.css" "$APP/app/static/"
sudo systemctl start adops
sleep 3
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
curl -s -o /dev/null -w "adslib_%{http_code}\n" http://127.0.0.1:8000/ads-library
grep -c ads-library "$APP/app/templates/_rail.html"
echo DEPLOY_ADS_LIBRARY_OK

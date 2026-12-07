#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_chrome
sudo systemctl stop adops || true
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/db.py" "$APP/app/"
cp "$SRC/account.py" "$APP/app/services/"
cp "$SRC/csrf.py" "$APP/app/services/"
cp "$SRC/_rail.html" "$APP/app/templates/"
cp "$SRC/_topchrome.html" "$APP/app/templates/"
cp "$SRC/account.html" "$APP/app/templates/"
cp "$SRC/auth_2fa.html" "$APP/app/templates/"
cp "$SRC/index.html" "$APP/app/templates/"
cp "$SRC/reports.html" "$APP/app/templates/"
cp "$SRC/connections.html" "$APP/app/templates/"
cp "$SRC/ads_library.html" "$APP/app/templates/"
cp "$SRC/style.css" "$APP/app/static/"
cp "$SRC/chrome.js" "$APP/app/static/"
cp "$SRC/app.js" "$APP/app/static/"
cp "$SRC/requirements.txt" "$APP/"
"$APP/.venv/bin/pip" install -q pyotp qrcode
sudo systemctl start adops
sleep 3
systemctl is-active adops
curl -s -o /dev/null -w "home_%{http_code}\n" http://127.0.0.1:8000/
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
curl -s -o /dev/null -w "account_%{http_code}\n" http://127.0.0.1:8000/account
echo DEPLOY_CHROME_OK

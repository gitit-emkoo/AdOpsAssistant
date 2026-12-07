#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_google_oauth_fix
sudo systemctl stop adops || true
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/active_ads.py" "$APP/app/services/"
cp "$SRC/connections.py" "$APP/app/services/"
cp "$SRC/oauth.py" "$APP/app/services/"
cp "$SRC/index.html" "$APP/app/templates/"
cp "$SRC/connections.html" "$APP/app/templates/"
cp "$SRC/_rail.html" "$APP/app/templates/"
cp "$SRC/ads_library.html" "$APP/app/templates/"
cp "$SRC/auth.html" "$APP/app/templates/"
cp "$SRC/forgot_password.html" "$APP/app/templates/"
cp "$SRC/reset_password.html" "$APP/app/templates/"
cp "$SRC/_notify_modal.html" "$APP/app/templates/"
cp "$SRC/app.js" "$APP/app/static/"
cp "$SRC/style.css" "$APP/app/static/"
cp "$SRC/notify.js" "$APP/app/static/"
cp "$SRC/ads_library.js" "$APP/app/static/"
sudo systemctl start adops
sleep 4
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
curl -s -o /dev/null -w "adslib_%{http_code}\n" http://127.0.0.1:8000/ads-library
grep -c "_request_oauth_base_url\|ads-library\|calPopoverAdd" "$APP/app/main.py" "$APP/app/templates/_rail.html" "$APP/app/templates/index.html" || true
echo DEPLOY_GOOGLE_OAUTH_FIX_OK

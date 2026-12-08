#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_seo
sudo systemctl stop adops || true
mkdir -p "$APP/app/collectors" "$APP/app/services" "$APP/app/templates" "$APP/scripts" "$APP/docs" "$APP/logs"
cp "$SRC/db.py" "$APP/app/"
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/gsc.py" "$APP/app/collectors/"
cp "$SRC/seo.py" "$APP/app/services/"
cp "$SRC/oauth.py" "$APP/app/services/"
cp "$SRC/connections.py" "$APP/app/services/"
cp "$SRC/seo.html" "$APP/app/templates/"
cp "$SRC/connections.html" "$APP/app/templates/"
cp "$SRC/_rail.html" "$APP/app/templates/"
cp "$SRC/_topchrome.html" "$APP/app/templates/"
cp "$SRC/collect_seo_daily.py" "$APP/scripts/"
cp "$SRC/seo-search-console.md" "$APP/docs/"
sudo systemctl start adops
sleep 3
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
curl -s -o /dev/null -w "seo_%{http_code}\n" http://127.0.0.1:8000/seo
curl -s -o /dev/null -w "gsc_start_%{http_code}\n" http://127.0.0.1:8000/oauth/gsc/start
grep -c "검색 노출" "$APP/app/templates/_rail.html"
echo DEPLOY_SEO_OK

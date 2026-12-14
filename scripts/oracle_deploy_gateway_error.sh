#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_gateway_err
NGINX_SITE=/etc/nginx/sites-enabled/adops

mkdir -p "$APP/app/static/errors" "$APP/app/templates" "$APP/deploy"
cp "$SRC/502_static.html" "$APP/app/static/errors/502.html"
cp "$SRC/502.html" "$APP/app/templates/"
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/nginx-adops.conf" "$APP/deploy/nginx-adops.conf"

# www-readable copy for nginx (avoids /home/ubuntu 750 → 403)
sudo mkdir -p /var/www/adpulse-errors
sudo cp "$SRC/502_static.html" /var/www/adpulse-errors/502.html
sudo chmod 755 /var/www/adpulse-errors
sudo chmod 644 /var/www/adpulse-errors/502.html

sudo cp "$APP/deploy/nginx-adops.conf" "$NGINX_SITE"
sudo nginx -t
sudo systemctl reload nginx

sudo systemctl restart adops
sleep 5
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login

# Simulate upstream down: stop briefly and hit nginx locally with Host header
sudo systemctl stop adops
sleep 1
code=$(curl -sk -o /tmp/gw502.html -w "%{http_code}" -H "Host: adpulse.coreset.im" https://127.0.0.1/login || true)
sudo systemctl start adops
sleep 5
systemctl is-active adops
echo "gateway_probe_http_$code"
grep -c "일시적으로 연결할 수 없습니다" /tmp/gw502.html || true
test -f /var/www/adpulse-errors/502.html && echo static_502_ok
echo DEPLOY_GATEWAY_ERROR_OK

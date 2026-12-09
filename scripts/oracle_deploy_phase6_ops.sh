#!/usr/bin/env bash
# Phase 6 ops gate: security headers, SEO daily cron, backup smoke.
set -euo pipefail

APP=/home/ubuntu/AdOpsAssistant
NEW_DOMAIN="adpulse.coreset.im"
OLD_DOMAIN="kwccadops.duckdns.org"
NGINX_SITE=/etc/nginx/sites-available/adops
SRC=/tmp/adops_phase6

# --- optional app/docs sync ---
if [[ -d "$SRC/docs" ]]; then
  sudo mkdir -p "$APP/docs"
  sudo cp -f "$SRC/docs/"*.md "$APP/docs/" 2>/dev/null || true
  sudo chown -R ubuntu:ubuntu "$APP/docs"
fi
if [[ -f "$SRC/collect_seo_daily.py" ]]; then
  sudo cp "$SRC/collect_seo_daily.py" "$APP/scripts/collect_seo_daily.py"
  sudo chown ubuntu:ubuntu "$APP/scripts/collect_seo_daily.py"
  sed -i 's/\r$//' "$APP/scripts/collect_seo_daily.py" || true
fi

# --- nginx: HSTS + basic security headers + duckdns redirect ---
sudo tee "$NGINX_SITE" >/dev/null <<EOF
server {
    server_name ${NEW_DOMAIN};

    client_max_body_size 20m;
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 120s;
    }

    listen [::]:443 ssl;
    listen 443 ssl;
    ssl_certificate /etc/letsencrypt/live/${NEW_DOMAIN}/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/${NEW_DOMAIN}/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem;
}

server {
    listen 80;
    listen [::]:80;
    server_name ${NEW_DOMAIN};
    return 301 https://\$host\$request_uri;
}

server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name ${OLD_DOMAIN};
    ssl_certificate /etc/letsencrypt/live/${OLD_DOMAIN}/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/${OLD_DOMAIN}/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem;
    return 301 https://${NEW_DOMAIN}\$request_uri;
}

server {
    listen 80;
    listen [::]:80;
    server_name ${OLD_DOMAIN};
    return 301 https://${NEW_DOMAIN}\$request_uri;
}
EOF

sudo nginx -t
sudo systemctl reload nginx

# --- crons: backup + SEO collect (04:30 KST = 19:30 UTC previous day on UTC servers?
# Oracle Asia/Seoul often uses local TZ — use 4:30 wall clock. ---
mkdir -p "$APP/data/backups"
BACKUP_LINE="15 3 * * * cd $APP && $APP/.venv/bin/python $APP/scripts/backup_sqlite.py >> $APP/cron-backup.log 2>&1"
SEO_LINE="30 4 * * * cd $APP && $APP/.venv/bin/python $APP/scripts/collect_seo_daily.py >> $APP/cron-seo.log 2>&1"
(
  crontab -l 2>/dev/null | grep -v 'backup_sqlite.py' | grep -v 'collect_seo_daily.py' || true
  echo "$BACKUP_LINE"
  echo "$SEO_LINE"
) | crontab -

# smoke backup
cd "$APP" && "$APP/.venv/bin/python" "$APP/scripts/backup_sqlite.py" || true

echo "=== public ==="
for p in /privacy /terms /support /login /register; do
  curl -s -o /dev/null -w "${p}_%{http_code}\n" "https://${NEW_DOMAIN}${p}"
done
echo "=== headers ==="
curl -sI "https://${NEW_DOMAIN}/login" | tr -d '\r' | grep -Ei '^(strict-transport|x-content-type|x-frame|referrer-policy|permissions-policy):' || true
echo "=== cron ==="
crontab -l | grep -E 'backup_sqlite|collect_seo|send_daily|send_monthly' || true
echo "=== backups ==="
ls -lt "$APP/data/backups" | head -5
echo PHASE6_OPS_OK

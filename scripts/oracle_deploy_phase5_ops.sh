#!/usr/bin/env bash
# Phase 5 ops: HSTS on primary host, SQLite backup cron, deploy rate_limit.
set -euo pipefail

APP=/home/ubuntu/AdOpsAssistant
NEW_DOMAIN="adpulse.coreset.im"
OLD_DOMAIN="kwccadops.duckdns.org"
NGINX_SITE=/etc/nginx/sites-available/adops
SRC=/tmp/adops_phase5

# --- app files ---
if [[ -f "$SRC/main.py" ]]; then
  sudo cp "$SRC/main.py" "$APP/app/main.py"
fi
if [[ -f "$SRC/rate_limit.py" ]]; then
  sudo cp "$SRC/rate_limit.py" "$APP/app/services/rate_limit.py"
fi
sudo chown ubuntu:ubuntu "$APP/app/main.py" "$APP/app/services/rate_limit.py" 2>/dev/null || true

# --- nginx: coreset with HSTS + duckdns redirect-only ---
sudo tee "$NGINX_SITE" >/dev/null <<EOF
server {
    server_name ${NEW_DOMAIN};

    client_max_body_size 20m;
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;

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

# --- backup cron (03:15 daily) ---
mkdir -p "$APP/data/backups"
CRON_LINE="15 3 * * * cd $APP && $APP/.venv/bin/python $APP/scripts/backup_sqlite.py >> $APP/cron-backup.log 2>&1"
(crontab -l 2>/dev/null | grep -v 'backup_sqlite.py' || true; echo "$CRON_LINE") | crontab -

# ensure backup script present
if [[ -f "$SRC/backup_sqlite.py" ]]; then
  sudo cp "$SRC/backup_sqlite.py" "$APP/scripts/backup_sqlite.py"
  sudo chown ubuntu:ubuntu "$APP/scripts/backup_sqlite.py"
  sed -i 's/\r$//' "$APP/scripts/backup_sqlite.py" || true
fi

# smoke backup once
cd "$APP" && "$APP/.venv/bin/python" "$APP/scripts/backup_sqlite.py" || true

sudo systemctl restart adops
sleep 3
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" "https://${NEW_DOMAIN}/login"
curl -sI "https://${NEW_DOMAIN}/login" | tr -d '\r' | grep -i '^strict-transport-security' || echo 'HSTS_MISSING'
crontab -l | grep backup_sqlite || echo 'BACKUP_CRON_MISSING'
ls -lt "$APP/data/backups" | head -5
echo PHASE5_OPS_OK

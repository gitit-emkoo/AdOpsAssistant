#!/usr/bin/env bash
# Retire kwccadops.duckdns.org as an app host: 301 → adpulse.coreset.im only.
set -euo pipefail

NEW_DOMAIN="adpulse.coreset.im"
OLD_DOMAIN="kwccadops.duckdns.org"
NGINX_SITE=/etc/nginx/sites-available/adops
ENV_FILE=/home/ubuntu/AdOpsAssistant/.env
APP_UPSTREAM="127.0.0.1:8000"

sudo tee "$NGINX_SITE" >/dev/null <<EOF
# Primary app host
server {
    server_name ${NEW_DOMAIN};

    client_max_body_size 20m;

    location / {
        proxy_pass http://${APP_UPSTREAM};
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

# Legacy duckdns → permanent redirect (bookmark safety). Not an app host.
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

# Keep APP_BASE_URL on coreset
if [[ -f "$ENV_FILE" ]]; then
  if grep -q '^APP_BASE_URL=' "$ENV_FILE"; then
    sed -i "s|^APP_BASE_URL=.*|APP_BASE_URL=https://${NEW_DOMAIN}|" "$ENV_FILE"
  else
    echo "APP_BASE_URL=https://${NEW_DOMAIN}" >> "$ENV_FILE"
  fi
fi

echo "=== checks ==="
grep '^APP_BASE_URL=' "$ENV_FILE" || true
curl -s -o /dev/null -w "coreset_login_%{http_code}\n" "https://${NEW_DOMAIN}/login"
curl -s -o /dev/null -w "duck_http_%{http_code}_redir_%{redirect_url}\n" "http://${OLD_DOMAIN}/login"
curl -s -o /dev/null -w "duck_https_%{http_code}_redir_%{redirect_url}\n" "https://${OLD_DOMAIN}/login"
echo "DUCKDNS_CLEANUP_OK"
echo "Next (manual): remove ${OLD_DOMAIN} from Google OAuth Authorized domains + Redirect URIs."
echo "Optional later: certbot delete --cert-name ${OLD_DOMAIN} and drop redirect blocks."

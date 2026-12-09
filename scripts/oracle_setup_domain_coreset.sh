#!/usr/bin/env bash
# Add adpulse.coreset.im, issue cert, switch APP_BASE_URL.
# After cutover, run oracle_cleanup_duckdns.sh so duckdns is redirect-only.
set -euo pipefail

NEW_DOMAIN="adpulse.coreset.im"
OLD_DOMAIN="kwccadops.duckdns.org"
APP_UPSTREAM="127.0.0.1:8000"
ENV_FILE=/home/ubuntu/AdOpsAssistant/.env
NGINX_SITE=/etc/nginx/sites-available/adops

LE_EMAIL=$(grep -E '^EMAIL_FROM=' "$ENV_FILE" | head -1 | cut -d= -f2- | tr -d '\r' | cut -d',' -f1)
if [[ -z "${LE_EMAIL}" ]]; then
  LE_EMAIL=$(grep -E '^EMAIL_TO=' "$ENV_FILE" | head -1 | cut -d= -f2- | tr -d '\r' | cut -d',' -f1)
fi
if [[ -z "${LE_EMAIL}" ]]; then
  LE_EMAIL="cokwcc@gmail.com"
fi

sudo DEBIAN_FRONTEND=noninteractive apt-get install -y nginx certbot python3-certbot-nginx

sudo iptables -C INPUT -p tcp --dport 80 -j ACCEPT 2>/dev/null \
  || sudo iptables -I INPUT 5 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -C INPUT -p tcp --dport 443 -j ACCEPT 2>/dev/null \
  || sudo iptables -I INPUT 5 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save || true

# Preserve existing duckdns SSL block; ensure HTTP server for new domain exists for certbot.
if ! sudo grep -q "server_name ${NEW_DOMAIN}" "$NGINX_SITE"; then
  sudo tee -a "$NGINX_SITE" >/dev/null <<EOF

server {
    listen 80;
    listen [::]:80;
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
}
EOF
fi

sudo nginx -t
sudo systemctl reload nginx

# Issue/renew cert for new domain (nginx plugin will add 443 + redirect)
sudo certbot --nginx \
  -d "$NEW_DOMAIN" \
  --non-interactive \
  --agree-tos \
  --email "$LE_EMAIL" \
  --redirect

# Switch app base URL to new domain
if grep -q '^APP_BASE_URL=' "$ENV_FILE"; then
  sed -i "s|^APP_BASE_URL=.*|APP_BASE_URL=https://${NEW_DOMAIN}|" "$ENV_FILE"
else
  echo "APP_BASE_URL=https://${NEW_DOMAIN}" >> "$ENV_FILE"
fi

sudo systemctl restart adops
sleep 3

echo "=== checks ==="
grep '^APP_BASE_URL=' "$ENV_FILE"
curl -s -o /dev/null -w "uvicorn_%{http_code}\n" http://127.0.0.1:8000/api/health || true
curl -s -o /dev/null -w "https_new_%{http_code}\n" --resolve "${NEW_DOMAIN}:443:127.0.0.1" "https://${NEW_DOMAIN}/login" || true
curl -s -o /dev/null -w "https_old_%{http_code}\n" --resolve "${OLD_DOMAIN}:443:127.0.0.1" "https://${OLD_DOMAIN}/login" || true
echo "DOMAIN_CORESET_OK"

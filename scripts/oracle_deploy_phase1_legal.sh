#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_phase1
sudo systemctl stop adops || true
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/config.py" "$APP/app/"
cp "$SRC/legal_docs.py" "$APP/app/services/"
cp "$SRC/legal.html" "$APP/app/templates/"
cp "$SRC/auth.html" "$APP/app/templates/"
cp "$SRC/_rail.html" "$APP/app/templates/"
cp "$SRC/style.css" "$APP/app/static/"

# 오픈 베타: 공개 가입 + 지원 이메일
if grep -q '^ALLOW_REGISTER=' "$APP/.env" 2>/dev/null; then
  sed -i 's/^ALLOW_REGISTER=.*/ALLOW_REGISTER=true/' "$APP/.env"
else
  echo 'ALLOW_REGISTER=true' >> "$APP/.env"
fi
if grep -q '^SUPPORT_EMAIL=' "$APP/.env" 2>/dev/null; then
  sed -i 's/^SUPPORT_EMAIL=.*/SUPPORT_EMAIL=cokwcc@gmail.com/' "$APP/.env"
else
  echo 'SUPPORT_EMAIL=cokwcc@gmail.com' >> "$APP/.env"
fi

sudo systemctl start adops
sleep 2
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
curl -s -o /dev/null -w "register_%{http_code}\n" http://127.0.0.1:8000/register
curl -s -o /dev/null -w "privacy_%{http_code}\n" http://127.0.0.1:8000/privacy
curl -s -o /dev/null -w "terms_%{http_code}\n" http://127.0.0.1:8000/terms
"$APP/.venv/bin/python" -c "from app.config import get_settings; get_settings.cache_clear(); s=get_settings(); print('allow_reg', s.allow_register, 'support', s.support_email)"
echo DEPLOY_PHASE1_LEGAL_OK

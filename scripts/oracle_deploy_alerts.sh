#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_alerts
sudo systemctl stop adops || true
cp "$SRC/db.py" "$APP/app/"
cp "$SRC/alerts.py" "$APP/app/services/"
mkdir -p "$APP/scripts"
cp "$SRC/send_alerts.py" "$APP/scripts/"
cd "$APP"
.venv/bin/python -c "from app.db import init_db; init_db(); print('db_ok')"
# cron: 30분마다 점검 → 새 이상(시작/종료/급변 등) 있을 때만 메일
CRON_LINE='*/30 * * * * cd /home/ubuntu/AdOpsAssistant && .venv/bin/python scripts/send_alerts.py >> /home/ubuntu/AdOpsAssistant/logs/alerts.log 2>&1'
mkdir -p /home/ubuntu/AdOpsAssistant/logs
( crontab -l 2>/dev/null | grep -v 'scripts/send_alerts.py' ; echo "$CRON_LINE" ) | crontab -
sudo systemctl start adops
sleep 2
systemctl is-active adops
.venv/bin/python scripts/send_alerts.py --no-send | head -c 2000 || true
echo
echo DEPLOY_ALERTS_OK

#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_alerts
sudo systemctl stop adops || true
cp "$SRC/db.py" "$APP/app/"
cp "$SRC/alerts.py" "$APP/app/services/"
mkdir -p "$APP/scripts" "$APP/docs" "$APP/app/static" "$APP/app/templates"
cp "$SRC/send_alerts.py" "$APP/scripts/"
# landing polish shipped with same commit
if [[ -f "$SRC/landing.css" ]]; then cp "$SRC/landing.css" "$APP/app/static/"; fi
if [[ -f "$SRC/landing.js" ]]; then cp "$SRC/landing.js" "$APP/app/static/"; fi
if [[ -f "$SRC/landing.html" ]]; then cp "$SRC/landing.html" "$APP/app/templates/"; fi
if [[ -f "$SRC/public-launch-phases.md" ]]; then cp "$SRC/public-launch-phases.md" "$APP/docs/"; fi
cd "$APP"
.venv/bin/python -c "from app.db import init_db; init_db(); print('db_ok')"
# cron: every 30m — email only when new anomalies appear
CRON_LINE='*/30 * * * * cd /home/ubuntu/AdOpsAssistant && .venv/bin/python scripts/send_alerts.py >> /home/ubuntu/AdOpsAssistant/logs/alerts.log 2>&1'
mkdir -p /home/ubuntu/AdOpsAssistant/logs
( crontab -l 2>/dev/null | grep -v 'scripts/send_alerts.py' ; echo "$CRON_LINE" ) | crontab -
sudo systemctl start adops
sleep 2
systemctl is-active adops
.venv/bin/python scripts/send_alerts.py --no-send | head -c 2000 || true
echo
echo DEPLOY_ALERTS_OK

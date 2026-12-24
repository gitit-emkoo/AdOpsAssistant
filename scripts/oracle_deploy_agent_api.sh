#!/usr/bin/env bash
# Deploy agent API v1 + metric_snapshots user_id migration fix.
#
# Before running, copy these files from the muse/agent-api-plan branch
# (or main after merge) into /tmp/adops_agent_api/ on the server:
#   app/db.py                  -> db.py
#   app/main.py                -> main.py
#   app/services/account.py    -> account.py
#   app/services/agent_tokens.py -> agent_tokens.py
#   app/services/rate_limit.py -> rate_limit.py
#   app/templates/account.html -> account.html
#
# Rollback: restore files from the timestamped backup dir printed below,
# then `sudo systemctl restart adops`. The new agent_tokens tables are
# additive, so rolling back code does not require a DB restore.
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_agent_api
BACKUP=/tmp/adops_agent_api_backup_$(date +%Y%m%d-%H%M%S)

for f in db.py main.py account.py agent_tokens.py rate_limit.py account.html; do
  if [[ ! -f "$SRC/$f" ]]; then
    echo "missing $SRC/$f" >&2
    exit 1
  fi
done

mkdir -p "$BACKUP"
cp "$APP/app/db.py" "$APP/app/main.py" "$BACKUP/" || true
cp "$APP/app/services/account.py" "$APP/app/services/rate_limit.py" "$BACKUP/" || true
cp "$APP/app/templates/account.html" "$BACKUP/" || true
echo "backup: $BACKUP"

cd "$APP"
.venv/bin/python scripts/backup_sqlite.py || echo "db backup skipped"

sudo systemctl stop adops || true
cp "$SRC/db.py" "$APP/app/"
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/account.py" "$APP/app/services/"
cp "$SRC/agent_tokens.py" "$APP/app/services/"
cp "$SRC/rate_limit.py" "$APP/app/services/"
cp "$SRC/account.html" "$APP/app/templates/"
.venv/bin/python -c "from app.db import init_db; init_db(); print('db_ok')"
sudo systemctl start adops
sleep 2
systemctl is-active adops
curl -s http://127.0.0.1:8000/api/health
echo
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
curl -s -o /dev/null -w "agent_no_token_%{http_code}\n" http://127.0.0.1:8000/api/v1/agent/summary
echo DEPLOY_AGENT_API_OK

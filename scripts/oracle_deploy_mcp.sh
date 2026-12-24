#!/usr/bin/env bash
# Deploy MCP server files copied to /tmp/adops_mcp/ on the Oracle server.
# Expected: main.py, csrf.py, mcp_server.py, account.html
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_mcp
STAMP=$(date +%Y%m%d-%H%M%S)
BACKUP=/tmp/adops_mcp_backup_$STAMP

for f in main.py csrf.py mcp_server.py account.html; do
  test -f "$SRC/$f" || { echo "missing $SRC/$f"; exit 1; }
done

mkdir -p "$BACKUP"
cp "$APP/app/main.py" "$BACKUP/main.py"
cp "$APP/app/services/csrf.py" "$BACKUP/csrf.py"
cp "$APP/app/templates/account.html" "$BACKUP/account.html"
test -f "$APP/app/services/mcp_server.py" && cp "$APP/app/services/mcp_server.py" "$BACKUP/mcp_server.py" || true
echo "code_backup=$BACKUP"

cd "$APP"
.venv/bin/python scripts/backup_sqlite.py || true

sudo systemctl stop adops
cp "$SRC/main.py" "$APP/app/main.py"
cp "$SRC/csrf.py" "$APP/app/services/csrf.py"
cp "$SRC/mcp_server.py" "$APP/app/services/mcp_server.py"
cp "$SRC/account.html" "$APP/app/templates/account.html"
.venv/bin/python -c "from app.db import init_db; init_db(); print('db_ok')"
sudo systemctl start adops
sleep 5
systemctl is-active adops
curl -s http://127.0.0.1:8000/api/health; echo
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
curl -s -o /dev/null -w "mcp_no_token_%{http_code}\n" -X POST http://127.0.0.1:8000/mcp \
  -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
curl -s -o /dev/null -w "agent_summary_no_token_%{http_code}\n" http://127.0.0.1:8000/api/v1/agent/summary
echo "DEPLOY_MCP_OK backup=$BACKUP"

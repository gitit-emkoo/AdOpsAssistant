#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_p0_security
sudo systemctl stop adops || true
cp "$SRC/db.py" "$APP/app/"
cp "$SRC/config.py" "$APP/app/"
cp "$SRC/main.py" "$APP/app/"
cp "$SRC/base.py" "$APP/app/collectors/"
cp "$SRC/auth.py" "$APP/app/services/"
cp "$SRC/csrf.py" "$APP/app/services/"
cp "$SRC/chat.py" "$APP/app/services/"
cp "$SRC/tasks.py" "$APP/app/services/"
cp "$SRC/report.py" "$APP/app/services/"
cp "$SRC/integrations.py" "$APP/app/services/"
cp "$SRC/index.html" "$APP/app/templates/"
cp "$SRC/reports.html" "$APP/app/templates/"
cp "$SRC/connections.html" "$APP/app/templates/"
cp "$SRC/auth.html" "$APP/app/templates/"
cp "$SRC/app.js" "$APP/app/static/"
cd "$APP"
# Ensure product defaults in .env without wiping other keys
if grep -q '^DEMO_MODE=' .env 2>/dev/null; then
  sed -i 's/^DEMO_MODE=.*/DEMO_MODE=false/' .env
else
  echo 'DEMO_MODE=false' >> .env
fi
if grep -q '^ALLOW_REGISTER=' .env 2>/dev/null; then
  sed -i 's/^ALLOW_REGISTER=.*/ALLOW_REGISTER=false/' .env
else
  echo 'ALLOW_REGISTER=false' >> .env
fi
.venv/bin/python -c "from app.db import init_db; init_db(); from app.config import get_settings; get_settings.cache_clear(); s=get_settings(); print('db_ok', 'demo', s.demo_mode, 'allow_reg', s.allow_register)"
sudo systemctl start adops
sleep 2
systemctl is-active adops
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
curl -s -o /dev/null -w "expenses_%{http_code}\n" http://127.0.0.1:8000/api/expenses
curl -s -o /dev/null -w "report_run_%{http_code}\n" -X POST http://127.0.0.1:8000/api/report/run
echo DEPLOY_P0_SECURITY_OK

#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_x_ads
sudo systemctl stop adops || true
rsync -a "$SRC/app/" "$APP/app/"
if [[ -f "$SRC/.env.example" ]]; then
  cp "$SRC/.env.example" "$APP/.env.example"
fi
if [[ -f "$SRC/docs/public-launch-phases.md" ]]; then
  mkdir -p "$APP/docs"
  cp "$SRC/docs/public-launch-phases.md" "$APP/docs/public-launch-phases.md"
fi
cd "$APP"
source .venv/bin/activate
pip install -q -r requirements.txt
sudo systemctl start adops
sleep 3
sudo systemctl is-active adops
curl -s --max-time 10 http://127.0.0.1:8000/api/health || true
echo
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
curl -s -o /dev/null -w "connections_%{http_code}\n" http://127.0.0.1:8000/connections
echo DEPLOY_OK

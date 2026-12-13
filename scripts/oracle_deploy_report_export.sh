#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_report_export
sudo systemctl stop adops || true
# PDF 한글 폰트 (없으면 fpdf가 실패함)
sudo apt-get update -qq
sudo apt-get install -y -qq fonts-nanum fonts-nanum-coding || true
rsync -a "$SRC/app/" "$APP/app/"
cd "$APP"
source .venv/bin/activate
pip install -q -r requirements.txt
sudo systemctl start adops
sleep 4
sudo systemctl is-active adops
curl -s --max-time 15 http://127.0.0.1:8000/api/health || true
echo
curl -s -o /dev/null -w "login_%{http_code}\n" http://127.0.0.1:8000/login
echo DEPLOY_OK

#!/usr/bin/env bash
set -euo pipefail
APP=/home/ubuntu/AdOpsAssistant
SRC=/tmp/adops_fix_pop
sudo systemctl stop adops || true
cp "$SRC/index.html" "$APP/app/templates/"
cp "$SRC/app.js" "$APP/app/static/"
cp "$SRC/style.css" "$APP/app/static/"
sudo systemctl start adops
sleep 2
systemctl is-active adops
echo DEPLOY_FIX_POP_OK
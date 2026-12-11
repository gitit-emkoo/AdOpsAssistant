"""이상감지·광고 시작/종료 알림 (메일 + Slack).

사용:
  python scripts/send_alerts.py
  python scripts/send_alerts.py --no-send
  python scripts/send_alerts.py --user-id 1
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db import init_db
from app.services.alerts import run_alerts_all_users, run_alerts_for_user


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-send", action="store_true", help="메일/슬랙은 보내지 않고 감지만")
    parser.add_argument("--user-id", type=int, default=None, help="특정 사용자만")
    args = parser.parse_args()

    init_db()
    if args.user_id is not None:
        result = run_alerts_for_user(user_id=int(args.user_id), send=not args.no_send)
    else:
        result = run_alerts_all_users(send=not args.no_send)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())

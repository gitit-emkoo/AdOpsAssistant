"""월간 광고 성과 메일 발송 스크립트.

기본: 지난달 리포트를 사용자별로 만들어 메일 발송.
사용:
  python scripts/send_monthly_report.py
  python scripts/send_monthly_report.py --no-send
  python scripts/send_monthly_report.py --year 2026 --month 10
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
from app.services.report import run_monthly_report_all_users
from app.services.tasks import seed_default_tasks_if_empty


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-send", action="store_true", help="메일은 보내지 않고 리포트만 생성")
    parser.add_argument("--year", type=int, default=None)
    parser.add_argument("--month", type=int, default=None)
    args = parser.parse_args()

    init_db()
    seed_default_tasks_if_empty()
    result = run_monthly_report_all_users(
        year=args.year,
        month=args.month,
        send=not args.no_send,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())

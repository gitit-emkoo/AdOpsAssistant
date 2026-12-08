"""매일 Google Search Console 추적 키워드 지표 수집.

사용:
  python scripts/collect_seo_daily.py
  python scripts/collect_seo_daily.py --date 2026-03-05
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
from app.services.seo import default_metric_date, sync_all_sites


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect GSC SEO daily metrics")
    parser.add_argument(
        "--date",
        help="metric date YYYY-MM-DD (default: GSC lag day, usually D-3)",
    )
    args = parser.parse_args()

    init_db()
    metric_date = args.date or default_metric_date()
    result = sync_all_sites(metric_date=metric_date)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0 if result.get("ok") or result.get("total") == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

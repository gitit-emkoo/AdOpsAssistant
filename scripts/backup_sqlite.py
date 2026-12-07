"""SQLite DB 백업. cron 예: 0 3 * * * python scripts/backup_sqlite.py

보관: data/backups/assistant-YYYYMMDD-HHMMSS.db (최근 14개만 유지)
"""

from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import get_settings


def main() -> int:
    settings = get_settings()
    src = Path(settings.database_path)
    if not src.exists():
        print(f"missing db: {src}")
        return 1
    out_dir = src.parent / "backups"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = out_dir / f"assistant-{stamp}.db"
    shutil.copy2(src, dest)
    keep = sorted(out_dir.glob("assistant-*.db"), reverse=True)
    for old in keep[14:]:
        old.unlink(missing_ok=True)
    print(f"backup_ok {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

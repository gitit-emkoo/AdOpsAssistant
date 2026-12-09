"""One-shot: strip accidental marketing seed tasks from non-operator users."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.db import get_conn  # noqa: E402
from app.services.tasks import MARKETING_SEED_NOTE  # noqa: E402

def main() -> int:
    with get_conn() as conn:
        first = conn.execute("SELECT id, email FROM users ORDER BY id ASC LIMIT 1").fetchone()
        keep_id = int(first["id"]) if first else None
        users = conn.execute("SELECT id, email FROM users").fetchall()
        total = 0
        for u in users:
            uid = int(u["id"])
            email = (u["email"] or "").lower()
            if keep_id is not None and uid == keep_id:
                print(f"keep operator user={email}")
                continue
            cur = conn.execute(
                "DELETE FROM tasks WHERE user_id = ? AND notes = ?",
                (uid, MARKETING_SEED_NOTE),
            )
            deleted = cur.rowcount
            # auto-seeded recurring/samples that should not appear for public users
            cur2 = conn.execute(
                """
                DELETE FROM tasks
                WHERE user_id = ?
                  AND title IN (
                    '보험료 납부', '원천세 신고',
                    '부가세 예정 자료 정리', '메타 소재 3종 교체 검토'
                  )
                """,
                (uid,),
            )
            deleted += cur2.rowcount
            conn.execute(
                "DELETE FROM kv_cache WHERE cache_key = ?",
                (f"active_ads_today:u{uid}",),
            )
            if deleted:
                print(f"cleaned user={email} tasks={deleted}")
                total += deleted
        print(f"done total_deleted={total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Print Meta App Review / Live checklist URLs and scopes."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402
from app.services.oauth import meta_redirect_uri  # noqa: E402

META_SCOPES = "ads_read,business_management"


def main() -> None:
    get_settings.cache_clear()
    s = get_settings()
    base = (s.app_base_url or "").rstrip("/")
    print("=== Meta App Review / Live pack ===")
    print(f"APP_NAME            : {s.app_name}")
    print(f"APP_BASE_URL        : {base}")
    print(f"Homepage            : {base}/")
    print(f"Privacy             : {base}/privacy")
    print(f"Terms               : {base}/terms")
    print(f"Support             : {base}/support")
    print(f"Connections         : {base}/connections")
    print(f"Meta OAuth start    : {base}/oauth/meta/start")
    print(f"Meta redirect URI   : {meta_redirect_uri(s)}")
    print(f"Scopes (code)       : {META_SCOPES}")
    print(f"META_APP_ID set     : {bool(s.meta_app_id)}")
    print(f"META_APP_SECRET set : {bool(s.meta_app_secret)}")
    print(f"Support email       : {s.support_email}")
    print("Docs                 : docs/phase4-meta-live.md")
    print("====================================")
    print("Next: Business Verification → App Review Advanced for ads_read")
    print("      (+ business_management if keeping current OAuth scopes)")
    print("      → App mode Live")


if __name__ == "__main__":
    main()

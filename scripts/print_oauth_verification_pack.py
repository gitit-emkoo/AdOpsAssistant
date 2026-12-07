"""Print Google OAuth verification URLs/scopes from current settings."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402
from app.services.oauth import (  # noqa: E402
    GOOGLE_ADS_SCOPE,
    google_redirect_uri,
)


def main() -> None:
    get_settings.cache_clear()
    s = get_settings()
    base = s.app_base_url.rstrip("/")
    print("=== Google OAuth verification pack ===")
    print(f"APP_NAME          : {s.app_name}")
    print(f"APP_BASE_URL      : {base}")
    print(f"Homepage          : {base}")
    print(f"Privacy           : {base}/privacy")
    print(f"Terms             : {base}/terms")
    print(f"Support page      : {base}/support")
    print(f"Support email     : {s.support_email}")
    print(f"Google redirect   : {google_redirect_uri(s)}")
    print(f"Scopes (code)     : {GOOGLE_ADS_SCOPE}")
    print(f"ALLOW_REGISTER    : {s.allow_register}")
    print("======================================")
    if "duckdns.org" in base.lower():
        print(
            "NOTE: duckdns.org may block Google domain ownership verification. "
            "Prefer a domain you own before submitting OAuth verification."
        )


if __name__ == "__main__":
    main()

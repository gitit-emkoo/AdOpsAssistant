from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # Absolute path so cron/systemd work even when cwd is not the app root.
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AdPulse"
    app_tagline: str = "AI Assistant"
    app_base_url: str = "http://localhost:8000"
    demo_mode: bool = False
    allow_register: bool = False
    open_beta_seat_limit: int = 100
    support_email: str = "cokwcc@gmail.com"
    company_name: str = "KWCC(주)"
    company_ceo: str = "구은모"
    company_biz_number: str = "849-81-02606"
    company_mail_order: str = "2023-화성동탄-1793호"
    company_address: str = "경기도 화성시 동탄구 동탄대로 646-2, 907호"
    company_email: str = "admin@kwcc.im"
    company_phone: str = "0507-1351-4876"
    timezone: str = "Asia/Seoul"
    database_path: Path = DATA_DIR / "assistant.db"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.6-flash"

    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    email_from: str = ""
    email_to: str = ""

    google_ads_developer_token: str = ""
    google_ads_client_id: str = ""
    google_ads_client_secret: str = ""
    google_ads_refresh_token: str = ""
    google_ads_customer_id: str = ""
    google_ads_login_customer_id: str = ""

    meta_access_token: str = ""
    # 쉼표/공백으로 여러 계정: act_111,act_222
    meta_ad_account_id: str = ""
    meta_api_version: str = "v21.0"
    meta_app_id: str = ""
    meta_app_secret: str = ""
    meta_token_expires_at: str = ""

    # X (Twitter) Ads — OAuth2 PKCE + Ads API v12
    x_client_id: str = ""
    x_client_secret: str = ""
    x_access_token: str = ""
    x_refresh_token: str = ""
    x_ad_account_id: str = ""
    x_token_expires_at: str = ""

    # TikTok Marketing API v1.3 — long-lived access token
    tiktok_app_id: str = ""
    tiktok_app_secret: str = ""
    tiktok_access_token: str = ""
    tiktok_advertiser_id: str = ""

    # Slack Incoming Webhook OAuth — 운영자 앱 1개, 유저는 채널만 선택
    slack_client_id: str = ""
    slack_client_secret: str = ""

    @property
    def email_recipients(self) -> list[str]:
        return [e.strip() for e in self.email_to.split(",") if e.strip()]

    @property
    def meta_ad_account_ids(self) -> list[str]:
        raw = (self.meta_ad_account_id or "").replace(";", ",")
        ids: list[str] = []
        seen: set[str] = set()
        for part in raw.split(","):
            value = part.strip()
            if not value:
                continue
            if not value.startswith("act_"):
                value = f"act_{value}"
            if value not in seen:
                seen.add(value)
                ids.append(value)
        return ids

    @property
    def google_ads_customer_ids(self) -> list[str]:
        raw = (self.google_ads_customer_id or "").replace(";", ",")
        ids: list[str] = []
        seen: set[str] = set()
        for part in raw.split(","):
            value = part.strip().replace("-", "")
            if not value or value in seen:
                continue
            seen.add(value)
            ids.append(value)
        return ids

    @property
    def x_ad_account_ids(self) -> list[str]:
        raw = (self.x_ad_account_id or "").replace(";", ",")
        ids: list[str] = []
        seen: set[str] = set()
        for part in raw.split(","):
            value = part.strip()
            if not value or value in seen:
                continue
            seen.add(value)
            ids.append(value)
        return ids

    @property
    def tiktok_advertiser_ids(self) -> list[str]:
        raw = (self.tiktok_advertiser_id or "").replace(";", ",")
        ids: list[str] = []
        seen: set[str] = set()
        for part in raw.split(","):
            value = part.strip()
            if not value or value in seen:
                continue
            seen.add(value)
            ids.append(value)
        return ids

    @property
    def google_ads_configured(self) -> bool:
        # 2026-09 이후 developer token은 선택 사항(헤더에 있어도 무시될 수 있음).
        # OAuth + Customer ID(들) 만 있으면 실연동 시도합니다.
        return bool(
            self.google_ads_client_id
            and self.google_ads_client_secret
            and self.google_ads_refresh_token
            and self.google_ads_customer_ids
        )

    @property
    def meta_configured(self) -> bool:
        return bool(self.meta_access_token and self.meta_ad_account_ids)

    @property
    def meta_app_credentials_ready(self) -> bool:
        return bool(self.meta_app_id and self.meta_app_secret)

    @property
    def x_oauth_ready(self) -> bool:
        return bool(self.x_client_id and self.x_client_secret)

    @property
    def x_configured(self) -> bool:
        return bool(
            self.x_oauth_ready
            and (self.x_access_token or self.x_refresh_token)
            and self.x_ad_account_ids
        )

    @property
    def tiktok_oauth_ready(self) -> bool:
        return bool(self.tiktok_app_id and self.tiktok_app_secret)

    @property
    def slack_oauth_ready(self) -> bool:
        return bool(self.slack_client_id and self.slack_client_secret)

    @property
    def tiktok_configured(self) -> bool:
        return bool(
            self.tiktok_access_token and self.tiktok_advertiser_ids
        )

    @property
    def smtp_configured(self) -> bool:
        return bool(
            self.smtp_user
            and self.smtp_password
            and (self.email_from or self.smtp_user)
        )

    @property
    def email_configured(self) -> bool:
        # 대시보드 표시용: SMTP + (전역 EMAIL_TO 또는 SMTP만 있어도 연결로 봄)
        return self.smtp_configured

    @property
    def llm_configured(self) -> bool:
        return bool(self.gemini_api_key)


@lru_cache
def get_settings() -> Settings:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return Settings()

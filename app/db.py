import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from typing import Any, Iterator

from app.config import get_settings


SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL DEFAULT 0,
    team_id INTEGER,
    visibility TEXT NOT NULL DEFAULT 'personal',
    title TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    due_date TEXT,
    amount REAL,
    notes TEXT,
    status TEXT NOT NULL DEFAULT 'open',
    recurrence TEXT NOT NULL DEFAULT 'none',
    recur_day INTEGER,
    recur_weekday INTEGER,
    recur_weekdays TEXT,
    active_from TEXT,
    active_until TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS task_completions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL,
    occurrence_date TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    UNIQUE(task_id, occurrence_date)
);

CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL DEFAULT 0,
    spent_on TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'misc',
    vendor TEXT,
    amount REAL NOT NULL,
    notes TEXT,
    source TEXT NOT NULL DEFAULT 'manual',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS metric_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL DEFAULT 0,
    platform TEXT NOT NULL,
    metric_date TEXT NOT NULL,
    entity_id TEXT NOT NULL DEFAULT '',
    entity_name TEXT NOT NULL DEFAULT '',
    entity_type TEXT NOT NULL DEFAULT 'campaign',
    account_id TEXT NOT NULL DEFAULT '',
    spend REAL NOT NULL DEFAULT 0,
    impressions INTEGER NOT NULL DEFAULT 0,
    clicks INTEGER NOT NULL DEFAULT 0,
    installs REAL NOT NULL DEFAULT 0,
    conversions REAL NOT NULL DEFAULT 0,
    conversion_value REAL NOT NULL DEFAULT 0,
    raw_json TEXT,
    created_at TEXT NOT NULL,
    UNIQUE(user_id, platform, metric_date, entity_id)
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL DEFAULT 0,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    active_team_id INTEGER,
    onboarding_done INTEGER NOT NULL DEFAULT 0,
    email_verified INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_business_profiles (
    user_id INTEGER PRIMARY KEY,
    audience TEXT NOT NULL DEFAULT 'unknown',
    business_type TEXT NOT NULL DEFAULT '',
    channels_json TEXT NOT NULL DEFAULT '[]',
    goal TEXT NOT NULL DEFAULT '',
    focus_metrics_json TEXT NOT NULL DEFAULT '[]',
    profile_done INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS auth_tokens (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    purpose TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS agent_tokens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    token_hash TEXT NOT NULL UNIQUE,
    token_prefix TEXT NOT NULL DEFAULT '',
    scopes TEXT NOT NULL DEFAULT 'read',
    expires_at TEXT,
    last_used_at TEXT,
    revoked_at TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS agent_api_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    path TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(token_id) REFERENCES agent_tokens(id),
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS ad_connections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    platform TEXT NOT NULL,
    connection_key TEXT NOT NULL DEFAULT 'default',
    label TEXT NOT NULL DEFAULT '',
    access_token TEXT,
    refresh_token TEXT,
    expires_at TEXT,
    account_ids TEXT NOT NULL DEFAULT '',
    login_customer_id TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'connected',
    meta_json TEXT,
    updated_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(user_id, platform, connection_key),
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS oauth_states (
    state TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    platform TEXT NOT NULL,
    payload TEXT NOT NULL DEFAULT '{}',
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS monthly_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    year_month TEXT NOT NULL UNIQUE,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    insights TEXT,
    emailed_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sticky_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    body TEXT NOT NULL DEFAULT '',
    color TEXT NOT NULL DEFAULT 'yellow',
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS task_categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    slug TEXT NOT NULL,
    label TEXT NOT NULL,
    color_key TEXT NOT NULL DEFAULT 'general',
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(user_id, slug),
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS teams (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    invite_code TEXT NOT NULL UNIQUE,
    created_by INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(created_by) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS team_members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    team_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    role TEXT NOT NULL DEFAULT 'member',
    joined_at TEXT NOT NULL,
    UNIQUE(team_id, user_id),
    FOREIGN KEY(team_id) REFERENCES teams(id),
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS report_email_recipients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    email TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(user_id, email),
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS campaign_status_snapshots (
    user_id INTEGER NOT NULL,
    platform TEXT NOT NULL,
    campaign_id TEXT NOT NULL,
    campaign_name TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT '',
    snapshot_date TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_id, platform, campaign_id),
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS alert_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    alert_type TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    payload_json TEXT,
    alert_date TEXT NOT NULL,
    emailed_at TEXT,
    slacked_at TEXT,
    created_at TEXT NOT NULL,
    UNIQUE(user_id, fingerprint),
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS alert_slack_webhooks (
    user_id INTEGER PRIMARY KEY,
    webhook_url TEXT NOT NULL,
    channel_name TEXT NOT NULL DEFAULT '',
    team_name TEXT NOT NULL DEFAULT '',
    team_id TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL,
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS seo_sites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    team_id INTEGER,
    connection_id INTEGER NOT NULL,
    site_url TEXT NOT NULL,
    label TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active',
    last_error TEXT,
    last_synced_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(connection_id, site_url),
    FOREIGN KEY(user_id) REFERENCES users(id),
    FOREIGN KEY(connection_id) REFERENCES ad_connections(id)
);

CREATE TABLE IF NOT EXISTS seo_tracked_keywords (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    site_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    keyword TEXT NOT NULL,
    target_url TEXT NOT NULL DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(site_id, keyword),
    FOREIGN KEY(site_id) REFERENCES seo_sites(id),
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS seo_keyword_daily (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    site_id INTEGER NOT NULL,
    keyword_id INTEGER NOT NULL,
    metric_date TEXT NOT NULL,
    engine TEXT NOT NULL DEFAULT 'google',
    keyword TEXT NOT NULL,
    impressions INTEGER NOT NULL DEFAULT 0,
    clicks INTEGER NOT NULL DEFAULT 0,
    ctr REAL NOT NULL DEFAULT 0,
    position REAL NOT NULL DEFAULT 0,
    top_page TEXT NOT NULL DEFAULT '',
    fetched_at TEXT NOT NULL,
    UNIQUE(site_id, keyword_id, metric_date, engine),
    FOREIGN KEY(site_id) REFERENCES seo_sites(id),
    FOREIGN KEY(keyword_id) REFERENCES seo_tracked_keywords(id)
);

CREATE TABLE IF NOT EXISTS seo_query_insights (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    site_id INTEGER NOT NULL,
    query TEXT NOT NULL,
    page TEXT NOT NULL DEFAULT '',
    period_days INTEGER NOT NULL DEFAULT 28,
    impressions INTEGER NOT NULL DEFAULT 0,
    clicks INTEGER NOT NULL DEFAULT 0,
    ctr REAL NOT NULL DEFAULT 0,
    position REAL NOT NULL DEFAULT 0,
    refreshed_at TEXT NOT NULL,
    UNIQUE(site_id, query, page, period_days),
    FOREIGN KEY(site_id) REFERENCES seo_sites(id)
);

CREATE TABLE IF NOT EXISTS seo_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    site_id INTEGER NOT NULL,
    keyword_id INTEGER,
    user_id INTEGER NOT NULL,
    metric_date TEXT,
    title TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    task_id INTEGER,
    created_at TEXT NOT NULL,
    FOREIGN KEY(site_id) REFERENCES seo_sites(id),
    FOREIGN KEY(keyword_id) REFERENCES seo_tracked_keywords(id),
    FOREIGN KEY(user_id) REFERENCES users(id)
);
"""


def _connect() -> sqlite3.Connection:
    settings = get_settings()
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(settings.database_path, timeout=10)
    conn.row_factory = sqlite3.Row
    # WAL lets readers proceed while a collector writes; busy_timeout
    # waits briefly instead of failing with "database is locked".
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")


def _migrate_metric_snapshots(conn: sqlite3.Connection) -> None:
    """Allow multiple campaign rows per platform/day."""
    cols = {
        row["name"] for row in conn.execute("PRAGMA table_info(metric_snapshots)").fetchall()
    }
    if not cols:
        return
    if "user_id" in cols:
        # Newer per-user schema; _migrate_metric_snapshots_user_id owns it.
        # Rebuilding here would drop user_id and collapse every user's
        # rows onto the first user on each startup.
        return
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='metric_snapshots'"
    ).fetchone()
    sql = ((row["sql"] if row else "") or "").replace(" ", "").replace("\n", "")
    already_ok = "UNIQUE(platform,metric_date,entity_id)" in sql
    if already_ok and "entity_id" in cols:
        return

    entity_id_expr = "COALESCE(entity_id, '')" if "entity_id" in cols else "''"
    entity_name_expr = "COALESCE(entity_name, '')" if "entity_name" in cols else "''"
    entity_type_expr = (
        "COALESCE(entity_type, 'account')" if "entity_type" in cols else "'account'"
    )
    account_id_expr = "COALESCE(account_id, '')" if "account_id" in cols else "''"
    installs_expr = "COALESCE(installs, 0)" if "installs" in cols else "0"

    conn.execute("DROP TABLE IF EXISTS metric_snapshots_v2")
    conn.execute(
        """
        CREATE TABLE metric_snapshots_v2 (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            platform TEXT NOT NULL,
            metric_date TEXT NOT NULL,
            entity_id TEXT NOT NULL DEFAULT '',
            entity_name TEXT NOT NULL DEFAULT '',
            entity_type TEXT NOT NULL DEFAULT 'campaign',
            account_id TEXT NOT NULL DEFAULT '',
            spend REAL NOT NULL DEFAULT 0,
            impressions INTEGER NOT NULL DEFAULT 0,
            clicks INTEGER NOT NULL DEFAULT 0,
            installs REAL NOT NULL DEFAULT 0,
            conversions REAL NOT NULL DEFAULT 0,
            conversion_value REAL NOT NULL DEFAULT 0,
            raw_json TEXT,
            created_at TEXT NOT NULL,
            UNIQUE(platform, metric_date, entity_id)
        )
        """
    )
    conn.execute(
        f"""
        INSERT OR IGNORE INTO metric_snapshots_v2 (
            platform, metric_date, entity_id, entity_name, entity_type, account_id,
            spend, impressions, clicks, installs, conversions, conversion_value,
            raw_json, created_at
        )
        SELECT
            platform, metric_date,
            {entity_id_expr},
            {entity_name_expr},
            {entity_type_expr},
            {account_id_expr},
            spend, impressions, clicks,
            {installs_expr},
            conversions, conversion_value, raw_json, created_at
        FROM metric_snapshots
        """
    )
    conn.execute("DROP TABLE metric_snapshots")
    conn.execute("ALTER TABLE metric_snapshots_v2 RENAME TO metric_snapshots")


def _migrate_ad_connections(conn: sqlite3.Connection) -> None:
    """Allow multiple OAuth logins per platform (user_id, platform, connection_key)."""
    cols = {
        row["name"] for row in conn.execute("PRAGMA table_info(ad_connections)").fetchall()
    }
    if not cols:
        return
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='ad_connections'"
    ).fetchone()
    sql = ((row["sql"] if row else "") or "").replace(" ", "").replace("\n", "")
    if "UNIQUE(user_id,platform,connection_key)" in sql and "connection_key" in cols:
        _ensure_column(conn, "oauth_states", "payload", "payload TEXT NOT NULL DEFAULT '{}'")
        return

    conn.execute("DROP TABLE IF EXISTS ad_connections_v2")
    conn.execute(
        """
        CREATE TABLE ad_connections_v2 (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            platform TEXT NOT NULL,
            connection_key TEXT NOT NULL DEFAULT 'default',
            label TEXT NOT NULL DEFAULT '',
            access_token TEXT,
            refresh_token TEXT,
            expires_at TEXT,
            account_ids TEXT NOT NULL DEFAULT '',
            login_customer_id TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'connected',
            meta_json TEXT,
            updated_at TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(user_id, platform, connection_key),
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
        """
    )
    key_expr = "COALESCE(connection_key, 'default')" if "connection_key" in cols else "'default'"
    label_expr = "COALESCE(label, '')" if "label" in cols else "''"
    conn.execute(
        f"""
        INSERT OR IGNORE INTO ad_connections_v2 (
            user_id, platform, connection_key, label,
            access_token, refresh_token, expires_at, account_ids,
            login_customer_id, status, meta_json, updated_at, created_at
        )
        SELECT
            user_id, platform, {key_expr}, {label_expr},
            access_token, refresh_token, expires_at, account_ids,
            login_customer_id, status, meta_json, updated_at, created_at
        FROM ad_connections
        """
    )
    conn.execute("DROP TABLE ad_connections")
    conn.execute("ALTER TABLE ad_connections_v2 RENAME TO ad_connections")
    _ensure_column(conn, "oauth_states", "payload", "payload TEXT NOT NULL DEFAULT '{}'")


def _migrate_tasks_user_id(conn: sqlite3.Connection) -> None:
    """Assign orphaned tasks (user_id=0) to the first registered user."""
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(tasks)").fetchall()}
    if "user_id" not in cols:
        return
    first = conn.execute("SELECT id FROM users ORDER BY id ASC LIMIT 1").fetchone()
    if not first:
        return
    conn.execute(
        "UPDATE tasks SET user_id = ? WHERE user_id IS NULL OR user_id = 0",
        (int(first["id"]),),
    )


def _migrate_tasks_weekdays(conn: sqlite3.Connection) -> None:
    """Copy single recur_weekday into recur_weekdays CSV when empty."""
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(tasks)").fetchall()}
    if "recur_weekdays" not in cols:
        return
    conn.execute(
        """
        UPDATE tasks
        SET recur_weekdays = CAST(recur_weekday AS TEXT)
        WHERE recurrence = 'weekly'
          AND recur_weekday IS NOT NULL
          AND (recur_weekdays IS NULL OR trim(recur_weekdays) = '')
        """
    )


def _migrate_assign_user_id(conn: sqlite3.Connection, table: str) -> None:
    """Assign orphaned rows (user_id=0/NULL) to the first registered user."""
    cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if "user_id" not in cols:
        return
    first = conn.execute("SELECT id FROM users ORDER BY id ASC LIMIT 1").fetchone()
    if not first:
        return
    # OR IGNORE: an orphan row may duplicate a row the first user already
    # owns (e.g. metric_snapshots UNIQUE(user_id, platform, metric_date,
    # entity_id)). A plain UPDATE would raise IntegrityError and, because
    # this runs on every startup, put the app in a restart loop.
    conn.execute(
        f"UPDATE OR IGNORE {table} SET user_id = ? "
        "WHERE user_id IS NULL OR user_id = 0",
        (int(first["id"]),),
    )
    # Leftovers are exactly those conflicting duplicates; the first user's
    # own row already carries the data, so drop the orphans.
    conn.execute(f"DELETE FROM {table} WHERE user_id IS NULL OR user_id = 0")


def _migrate_metric_snapshots_user_id(conn: sqlite3.Connection) -> None:
    """Rebuild metric_snapshots with per-user unique key."""
    cols = {
        row["name"] for row in conn.execute("PRAGMA table_info(metric_snapshots)").fetchall()
    }
    if not cols:
        return
    sql = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='metric_snapshots'"
    ).fetchone()
    create_sql = (sql["sql"] if sql else "") or ""
    if "user_id" in cols and "UNIQUE(user_id, platform, metric_date, entity_id)" in create_sql.replace(
        " ", ""
    ).replace("\n", ""):
        return
    # Normalize spacing check
    compact = "".join(create_sql.split())
    if "user_id" in cols and "UNIQUE(user_id,platform,metric_date,entity_id)" in compact:
        return

    conn.execute(
        """
        CREATE TABLE metric_snapshots_uid (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL DEFAULT 0,
            platform TEXT NOT NULL,
            metric_date TEXT NOT NULL,
            entity_id TEXT NOT NULL DEFAULT '',
            entity_name TEXT NOT NULL DEFAULT '',
            entity_type TEXT NOT NULL DEFAULT 'campaign',
            account_id TEXT NOT NULL DEFAULT '',
            spend REAL NOT NULL DEFAULT 0,
            impressions INTEGER NOT NULL DEFAULT 0,
            clicks INTEGER NOT NULL DEFAULT 0,
            installs REAL NOT NULL DEFAULT 0,
            conversions REAL NOT NULL DEFAULT 0,
            conversion_value REAL NOT NULL DEFAULT 0,
            raw_json TEXT,
            created_at TEXT NOT NULL,
            UNIQUE(user_id, platform, metric_date, entity_id)
        )
        """
    )
    has_user = "user_id" in cols
    user_expr = "user_id" if has_user else "0"
    conn.execute(
        f"""
        INSERT OR IGNORE INTO metric_snapshots_uid (
            user_id, platform, metric_date, entity_id, entity_name, entity_type, account_id,
            spend, impressions, clicks, installs, conversions, conversion_value, raw_json, created_at
        )
        SELECT
            {user_expr}, platform, metric_date, entity_id, entity_name, entity_type, account_id,
            spend, impressions, clicks, installs, conversions, conversion_value, raw_json, created_at
        FROM metric_snapshots
        """
    )
    conn.execute("DROP TABLE metric_snapshots")
    conn.execute("ALTER TABLE metric_snapshots_uid RENAME TO metric_snapshots")


def _migrate_maptotable_rename(conn: sqlite3.Connection) -> None:
    """맵투테이블 → 맵투히어 (category slug + title)."""
    conn.execute(
        "UPDATE tasks SET category = 'maptohere' WHERE category = 'maptotable'"
    )
    conn.execute(
        """
        UPDATE tasks
        SET title = REPLACE(title, '맵투테이블', '맵투히어')
        WHERE title LIKE '%맵투테이블%'
        """
    )
    tables = {
        row["name"] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    if "task_categories" in tables:
        conn.execute(
            """
            UPDATE task_categories
            SET slug = 'maptohere', label = '맵투히어', color_key = 'maptohere'
            WHERE slug = 'maptotable'
            """
        )


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        _ensure_column(conn, "metric_snapshots", "installs", "installs REAL NOT NULL DEFAULT 0")
        _migrate_metric_snapshots(conn)
        _migrate_ad_connections(conn)
        _ensure_column(conn, "tasks", "recurrence", "recurrence TEXT NOT NULL DEFAULT 'none'")
        _ensure_column(conn, "tasks", "recur_day", "recur_day INTEGER")
        _ensure_column(conn, "tasks", "recur_weekday", "recur_weekday INTEGER")
        _ensure_column(conn, "tasks", "recur_weekdays", "recur_weekdays TEXT")
        _ensure_column(conn, "tasks", "active_from", "active_from TEXT")
        _ensure_column(conn, "tasks", "active_until", "active_until TEXT")
        _ensure_column(conn, "tasks", "user_id", "user_id INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "tasks", "team_id", "team_id INTEGER")
        _ensure_column(conn, "tasks", "visibility", "visibility TEXT NOT NULL DEFAULT 'personal'")
        _ensure_column(conn, "tasks", "sort_order", "sort_order INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "users", "active_team_id", "active_team_id INTEGER")
        _ensure_column(conn, "users", "onboarding_done", "onboarding_done INTEGER NOT NULL DEFAULT 0")
        # 기존 행은 DEFAULT 1로 채워짐. 신규 가입은 create_user에서 0으로 넣음.
        _ensure_column(conn, "users", "email_verified", "email_verified INTEGER NOT NULL DEFAULT 1")
        _ensure_column(conn, "users", "totp_secret", "totp_secret TEXT")
        _ensure_column(conn, "users", "totp_enabled", "totp_enabled INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "expenses", "user_id", "user_id INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "chat_messages", "user_id", "user_id INTEGER NOT NULL DEFAULT 0")
        _migrate_metric_snapshots_user_id(conn)
        _migrate_tasks_user_id(conn)
        _migrate_assign_user_id(conn, "expenses")
        _migrate_assign_user_id(conn, "chat_messages")
        _migrate_assign_user_id(conn, "metric_snapshots")
        _migrate_tasks_weekdays(conn)
        _migrate_maptotable_rename(conn)
        _ensure_column(conn, "alert_events", "slacked_at", "slacked_at TEXT")
        _ensure_column(conn, "alert_slack_webhooks", "channel_name", "channel_name TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "alert_slack_webhooks", "team_name", "team_name TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "alert_slack_webhooks", "team_id", "team_id TEXT NOT NULL DEFAULT ''")
        conn.executescript(
            """
            CREATE INDEX IF NOT EXISTS idx_metrics_user_date
                ON metric_snapshots(user_id, metric_date);
            CREATE INDEX IF NOT EXISTS idx_connections_user_platform
                ON ad_connections(user_id, platform);
            CREATE INDEX IF NOT EXISTS idx_alerts_user_date
                ON alert_events(user_id, alert_date);
            CREATE INDEX IF NOT EXISTS idx_agent_usage_token_time
                ON agent_api_usage(token_id, created_at);
            CREATE INDEX IF NOT EXISTS idx_chat_user_time
                ON chat_messages(user_id, created_at);
            """
        )


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def today_iso() -> str:
    return date.today().isoformat()

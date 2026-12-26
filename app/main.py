from __future__ import annotations

import json
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

from fastapi import Depends, FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from app.collectors import (
    collect_all_metrics,
    enrich_metrics_rows,
    get_metrics_between,
    get_metrics_by_date,
    get_recent_metrics,
)
from app.config import get_settings
from app.db import init_db
from app.services.active_ads import get_active_ads, get_campaign_adsets
from app.services.auth import (
    SESSION_COOKIE,
    authenticate,
    clear_session_cookie,
    count_users,
    create_session,
    create_user,
    current_user,
    destroy_session,
    set_session_cookie,
)
from app.services.chat import ask, recent_chat
from app.services.connections import (
    connection_status_summary,
    delete_connection,
    get_connection,
    list_connections,
    probe_google_connections,
    probe_meta_connections,
    save_oauth_state,
    consume_oauth_state,
    recent_platform_connection,
)
from app.services.integrations import (
    ensure_integration_table,
    extend_meta_token,
    integration_overview,
)
from app.services.logging_setup import get_logger
from app.services.oauth import (
    PLATFORM_GA4,
    PLATFORM_GSC,
    PLATFORM_TIKTOK,
    PLATFORM_X,
    exchange_ga4_code,
    exchange_google_bundle_code,
    exchange_google_code,
    exchange_gsc_code,
    exchange_meta_code,
    exchange_tiktok_code,
    exchange_x_code,
    ga4_authorize_url,
    google_authorize_url,
    google_bundle_authorize_url,
    gsc_authorize_url,
    make_pkce_pair,
    meta_authorize_url,
    refresh_meta_available_accounts,
    save_ga4_connection,
    save_google_bundle_connections,
    save_google_connection,
    save_gsc_connection,
    save_meta_connection,
    save_tiktok_connection,
    save_x_connection,
    tiktok_authorize_url,
    x_authorize_url,
)
from app.services.seo import (
    add_keyword,
    create_seo_action,
    deactivate_keyword,
    seo_page_context,
    sync_site,
    upsert_sites_from_selection,
)
from app.services.report import (
    build_monthly_report,
    list_monthly_report_records,
    previous_month,
    run_daily_report,
    run_monthly_report,
)
from app.services.categories import (
    create_category,
    delete_category,
    ensure_default_categories,
    update_category,
)
from app.services.report_recipients import (
    add_recipient as add_report_recipient,
    delete_recipient as delete_report_recipient,
    list_recipients as list_report_recipients,
)
from app.services.report_export import (
    SECTION_KEYS,
    SECTION_LABELS,
    build_report_pdf,
    build_report_xlsx,
    parse_sections,
)
from app.services.slack_webhooks import (
    clear_webhook as clear_slack_webhook,
    exchange_slack_code,
    post_text as post_slack_text,
    save_webhook as save_slack_webhook,
    slack_authorize_url,
    webhook_status as slack_webhook_status,
)
from app.services.teams import (
    create_team,
    get_active_team,
    join_team,
    leave_team,
    set_active_team,
    team_overview,
)
from app.services.legal_docs import (
    EFFECTIVE_DATE,
    LAST_REVISED,
    privacy_html,
    terms_html,
)
from app.services.csrf import (
    CSRF_COOKIE,
    CSRF_EXEMPT_PATHS,
    CSRF_FORM_FIELD,
    CSRF_HEADER,
    new_csrf_token,
    set_csrf_cookie,
    should_check_csrf,
    tokens_match,
)
from app.services.rate_limit import allow as rate_limit_allow
from app.services.rate_limit import client_ip as rate_limit_client_ip
from app.services.onboarding import dismiss_onboarding, onboarding_state
from app.services.business_profile import (
    channel_choice_from_list,
    active_ads_columns,
    dashboard_metric_cards,
    format_active_ad_metric,
    get_profile,
    is_profile_done,
    profile_options_for_template,
    save_profile,
)
from app.services.account import (
    begin_totp_setup,
    change_password,
    confirm_totp_setup,
    consume_pending_2fa,
    create_pending_2fa,
    delete_user_account,
    disable_totp,
    get_user_security,
    user_totp_enabled,
    verify_user_totp,
)
from app.services.auth_tokens import (
    consume_auth_token,
    get_user_by_email,
    is_email_verified,
    mark_email_verified,
    peek_auth_token,
    send_password_reset_email,
    send_verify_email,
    set_password,
)
from app.services.agent_tokens import (
    create_agent_token,
    list_agent_tokens,
    require_agent_user,
    revoke_agent_token,
)
from app.services.stickies import (
    create_note as create_sticky_note,
    delete_note as delete_sticky_note,
    ensure_default_sticky,
    list_notes as list_sticky_notes,
    reorder_notes as reorder_sticky_notes,
    update_note as update_sticky_note,
)
from app.services.tasks import (
    add_expense,
    calendar_month,
    complete_task,
    create_task,
    delete_task,
    ensure_user_task_defaults,
    get_task,
    list_expenses,
    list_tasks,
    monthly_expense_summary,
    reorder_tasks,
    set_task_done,
    update_task,
)

BASE_DIR = Path(__file__).resolve().parent


class CsrfJinjaTemplates(Jinja2Templates):
    def TemplateResponse(self, request: Request, name: str, context: dict | None = None, **kwargs):
        ctx = dict(context or {})
        token = request.cookies.get(CSRF_COOKIE) or new_csrf_token()
        ctx.setdefault("csrf_token", token)
        settings = get_settings()
        ctx.setdefault("allow_register", settings.allow_register)
        ctx.setdefault("support_email", settings.support_email)
        ctx.setdefault("company_name", settings.company_name)
        ctx.setdefault("company_ceo", settings.company_ceo)
        ctx.setdefault("company_biz_number", settings.company_biz_number)
        ctx.setdefault("company_mail_order", settings.company_mail_order)
        ctx.setdefault("company_address", settings.company_address)
        ctx.setdefault("company_email", settings.company_email)
        ctx.setdefault("company_phone", settings.company_phone)
        ctx.setdefault("app_tagline", settings.app_tagline)
        response = super().TemplateResponse(request, name, ctx, **kwargs)
        if not request.cookies.get(CSRF_COOKIE):
            set_csrf_cookie(response, token)
        return response


templates = CsrfJinjaTemplates(directory=str(BASE_DIR / "templates"))

logger = get_logger("main")

app = FastAPI(title="AdPulse")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


class RequestLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path.startswith("/static/"):
            return await call_next(request)
        started = time.perf_counter()
        response = await call_next(request)
        logger.info(
            "request",
            extra={
                "event": "http_request",
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            },
        )
        return response


class CsrfMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if should_check_csrf(request):
            cookie = request.cookies.get(CSRF_COOKIE)
            provided = request.headers.get(CSRF_HEADER)
            if not provided:
                content_type = (request.headers.get("content-type") or "").lower()
                if "application/x-www-form-urlencoded" in content_type:
                    body = await request.body()

                    async def receive():
                        return {
                            "type": "http.request",
                            "body": body,
                            "more_body": False,
                        }

                    request = Request(request.scope, receive)
                    from urllib.parse import parse_qs

                    form_map = parse_qs(body.decode("utf-8", errors="ignore"))
                    values = form_map.get(CSRF_FORM_FIELD) or []
                    provided = values[0] if values else None
            if not tokens_match(cookie, provided):
                if request.url.path.startswith("/api/"):
                    return JSONResponse(
                        {"detail": "CSRF 검증에 실패했습니다. 새로고침 후 다시 시도하세요."},
                        status_code=403,
                    )
                accept = request.headers.get("accept", "")
                if "text/html" in accept or "application/json" not in accept:
                    return templates.TemplateResponse(
                        request,
                        "403.html",
                        {
                            "app_name": get_settings().app_name,
                            "message": "요청 검증에 실패했습니다. 새로고침 후 다시 시도하세요.",
                        },
                        status_code=403,
                    )
                return JSONResponse(
                    {"detail": "CSRF 검증에 실패했습니다. 새로고침 후 다시 시도하세요."},
                    status_code=403,
                )
        response = await call_next(request)
        if (
            isinstance(response, Response)
            and not request.cookies.get(CSRF_COOKIE)
            and not request.url.path.startswith("/static/")
            # Do not overwrite a CSRF cookie the template already set on
            # this response; the form token must match the cookie.
            and CSRF_COOKIE
            not in " ".join(response.headers.getlist("set-cookie"))
        ):
            set_csrf_cookie(response)
        return response


app.add_middleware(CsrfMiddleware)


class AuthRateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.method == "POST" and request.url.path in {
            "/login",
            "/login/2fa",
            "/register",
            "/forgot-password",
            "/reset-password",
            "/verify-email/resend",
        }:
            ip = rate_limit_client_ip(request.headers.get, request.client.host if request.client else None)
            if not rate_limit_allow(request.url.path, ip):
                msg = "요청이 너무 많습니다. 잠시 후 다시 시도해 주세요."
                if request.url.path.startswith("/api/"):
                    return JSONResponse({"detail": msg}, status_code=429)
                return templates.TemplateResponse(
                    request,
                    "403.html",
                    {"app_name": get_settings().app_name, "message": msg},
                    status_code=429,
                )
        return await call_next(request)


app.add_middleware(AuthRateLimitMiddleware)

_UNVERIFIED_ALLOW_PREFIXES = ("/static/",)
_UNVERIFIED_ALLOW_PATHS = {
    "/login",
    "/login/2fa",
    "/register",
    "/forgot-password",
    "/reset-password",
    "/verify-email",
    "/verify-email/resend",
    "/logout",
    "/privacy",
    "/terms",
    "/support",
    "/api/health",
    "/onboarding/profile",
}


class RequireEmailVerifiedMiddleware(BaseHTTPMiddleware):
    """Block app use until email_verified; kick stale unverified sessions."""

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path.startswith(_UNVERIFIED_ALLOW_PREFIXES) or path in _UNVERIFIED_ALLOW_PATHS:
            return await call_next(request)
        user = current_user(request)
        if user and not user.get("email_verified"):
            destroy_session(request.cookies.get(SESSION_COOKIE))
            msg = quote("이메일 인증 후 이용할 수 있습니다. 받은편지함의 인증 링크를 확인해 주세요.")
            if path.startswith("/api/"):
                resp = JSONResponse(
                    {"detail": "이메일 인증이 필요합니다."},
                    status_code=403,
                )
            else:
                resp = RedirectResponse(f"/login?error={msg}", status_code=303)
            clear_session_cookie(resp)
            return resp
        return await call_next(request)


app.add_middleware(RequireEmailVerifiedMiddleware)
# Added last so it wraps the others and logs their rejections too.
app.add_middleware(RequestLogMiddleware)


def _forbidden_page(
    request: Request,
    message: str | None = None,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "403.html",
        {
            "app_name": get_settings().app_name,
            "message": message
            or "이 페이지에 대한 권한이 없거나, 지금은 이용할 수 없습니다.",
        },
        status_code=403,
    )


def _wants_html(request: Request) -> bool:
    accept = request.headers.get("accept", "")
    return "text/html" in accept or ("*/*" in accept and "application/json" not in accept)


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if request.url.path.startswith("/api/") or request.url.path == "/mcp":
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
    if exc.status_code == 404:
        return templates.TemplateResponse(
            request,
            "404.html",
            {"app_name": get_settings().app_name},
            status_code=404,
        )
    if exc.status_code == 403:
        if _wants_html(request):
            detail = exc.detail if isinstance(exc.detail, str) else None
            return _forbidden_page(request, detail)
        return JSONResponse({"detail": exc.detail}, status_code=403)
    if exc.status_code == 400 and _wants_html(request):
        detail = exc.detail if isinstance(exc.detail, str) else None
        return templates.TemplateResponse(
            request,
            "400.html",
            {"app_name": get_settings().app_name, "message": detail},
            status_code=400,
        )
    if exc.status_code == 401 and _wants_html(request):
        return RedirectResponse("/login", status_code=303)
    if exc.status_code in (502, 503, 504) and _wants_html(request):
        return templates.TemplateResponse(
            request,
            "502.html",
            {
                "app_name": get_settings().app_name,
                "code": exc.status_code,
                "message": (
                    exc.detail
                    if isinstance(exc.detail, str) and exc.detail
                    else "배포·재시작 중이거나 서버가 잠시 바쁩니다. 몇 초 뒤 다시 시도해 주세요."
                ),
            },
            status_code=exc.status_code,
        )
    if exc.status_code >= 500 and _wants_html(request):
        return templates.TemplateResponse(
            request,
            "500.html",
            {"app_name": get_settings().app_name},
            status_code=exc.status_code,
        )
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception(
        "unhandled exception",
        extra={"event": "unhandled_exception", "method": request.method, "path": request.url.path, "status": 500},
    )
    if request.url.path.startswith("/api/") or request.url.path == "/mcp":
        return JSONResponse({"detail": "Internal Server Error"}, status_code=500)
    if _wants_html(request):
        return templates.TemplateResponse(
            request,
            "500.html",
            {
                "app_name": get_settings().app_name,
                "message": "요청을 처리하는 중 문제가 발생했습니다. 잠시 후 다시 시도해 주세요.",
            },
            status_code=500,
        )
    return JSONResponse({"detail": "Internal Server Error"}, status_code=500)


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    ensure_integration_table()
    # Do not auto-seed operator marketing tasks into the first / every user.
    # Ensure at least one demo snapshot exists for the UI.
    # Collection failures must not prevent the web app from starting.
    if not get_recent_metrics(1):
        try:
            collect_all_metrics()
        except Exception as exc:  # noqa: BLE001
            logger.warning("startup metrics collect skipped: %s", exc, extra={"event": "startup_collect_skipped"})


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    refresh_metrics: bool = False


class TaskRequest(BaseModel):
    title: str
    category: str = "schedule"
    due_date: str | None = None
    amount: float | None = None
    notes: str | None = None
    recurrence: str = "none"
    recur_day: int | None = None
    recur_weekday: int | None = None
    recur_weekdays: list[int] | None = None
    active_from: str | None = None
    active_until: str | None = None
    visibility: str = "personal"


class TeamCreateRequest(BaseModel):
    name: str = Field(default="우리 팀", max_length=40)


class TeamJoinRequest(BaseModel):
    invite_code: str = Field(min_length=4, max_length=16)


class TaskCompleteRequest(BaseModel):
    occurrence_date: str | None = None


class TaskToggleRequest(BaseModel):
    occurrence_date: str | None = None
    done: bool = True


class TaskTitleRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class StickyCreateRequest(BaseModel):
    body: str = ""
    color: str = "yellow"


class StickyUpdateRequest(BaseModel):
    body: str | None = None
    color: str | None = None


class ReorderIdsRequest(BaseModel):
    ordered_ids: list[int] = Field(default_factory=list)


class CategoryCreateRequest(BaseModel):
    label: str = Field(min_length=1, max_length=40)


class CategoryUpdateRequest(BaseModel):
    label: str = Field(min_length=1, max_length=40)


class ExpenseRequest(BaseModel):
    amount: float
    category: str = "misc"
    vendor: str | None = None
    notes: str | None = None
    spent_on: str | None = None


class MetaExtendRequest(BaseModel):
    short_token: str | None = None


def _parse_metric_date(value: str | None) -> date:
    if not value:
        return date.today() - timedelta(days=1)
    return datetime.strptime(value, "%Y-%m-%d").date()


def _require_user(request: Request) -> dict:
    user = current_user(request)
    if user:
        return user
    raise HTTPException(status_code=401, detail="로그인이 필요합니다.")


def _html_user_or_redirect(request: Request):
    user = current_user(request)
    if user:
        return user
    return RedirectResponse("/login", status_code=303)


@app.get("/privacy", response_class=HTMLResponse)
def privacy_page(request: Request) -> HTMLResponse:
    settings = get_settings()
    return templates.TemplateResponse(
        request,
        "legal.html",
        {
            "app_name": settings.app_name,
            "title": "개인정보 처리방침",
            "effective_date": EFFECTIVE_DATE,
            "last_revised": LAST_REVISED,
            "support_email": settings.support_email,
            "content": privacy_html(
                app_name=settings.app_name,
                support_email=settings.support_email,
            ),
        },
    )


@app.get("/terms", response_class=HTMLResponse)
def terms_page(request: Request) -> HTMLResponse:
    settings = get_settings()
    return templates.TemplateResponse(
        request,
        "legal.html",
        {
            "app_name": settings.app_name,
            "title": "이용약관",
            "effective_date": EFFECTIVE_DATE,
            "last_revised": LAST_REVISED,
            "support_email": settings.support_email,
            "content": terms_html(
                app_name=settings.app_name,
                support_email=settings.support_email,
            ),
        },
    )


@app.get("/support", response_class=HTMLResponse)
def support_page(request: Request) -> HTMLResponse:
    settings = get_settings()
    return templates.TemplateResponse(
        request,
        "support.html",
        {
            "app_name": settings.app_name,
            "support_email": settings.support_email,
            "app_base_url": settings.app_base_url.rstrip("/"),
            "allow_register": settings.allow_register,
        },
    )


@app.get("/login", response_class=HTMLResponse)
def login_page(
    request: Request,
    error: str | None = None,
    message: str | None = None,
    email: str | None = None,
    resend: str | None = None,
) -> HTMLResponse:
    user = current_user(request)
    if user and user.get("email_verified"):
        return RedirectResponse("/", status_code=303)
    settings = get_settings()
    return templates.TemplateResponse(
        request,
        "auth.html",
        {
            "app_name": settings.app_name,
            "title": "로그인",
            "mode": "login",
            "form_action": "/login",
            "submit_label": "로그인",
            "error": error,
            "message": message,
            "email": email or "",
            "show_resend_verify": resend == "1",
        },
    )


@app.post("/login")
def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
):
    user = authenticate(email, password)
    if not user:
        return templates.TemplateResponse(
            request,
            "auth.html",
            {
                "app_name": get_settings().app_name,
                "title": "로그인",
                "mode": "login",
                "form_action": "/login",
                "submit_label": "로그인",
                "error": "이메일 또는 비밀번호가 올바르지 않습니다.",
                "email": email,
                "show_resend_verify": False,
            },
            status_code=400,
        )
    if not user.get("email_verified"):
        return templates.TemplateResponse(
            request,
            "auth.html",
            {
                "app_name": get_settings().app_name,
                "title": "로그인",
                "mode": "login",
                "form_action": "/login",
                "submit_label": "로그인",
                "error": "이메일 인증이 필요합니다. 가입 시 받은 인증 메일의 링크를 눌러 주세요.",
                "email": email,
                "show_resend_verify": True,
            },
            status_code=403,
        )
    if user_totp_enabled(int(user["id"])):
        pending = create_pending_2fa(int(user["id"]))
        resp = RedirectResponse("/login/2fa", status_code=303)
        secure = (get_settings().app_base_url or "").lower().startswith("https")
        resp.set_cookie(
            "adops_2fa",
            pending,
            httponly=True,
            samesite="lax",
            secure=secure,
            max_age=600,
            path="/",
        )
        set_csrf_cookie(resp)
        return resp
    token = create_session(int(user["id"]))
    resp = RedirectResponse("/", status_code=303)
    set_session_cookie(resp, token)
    set_csrf_cookie(resp)
    return resp


@app.get("/login/2fa", response_class=HTMLResponse)
def login_2fa_page(request: Request, error: str | None = None) -> HTMLResponse:
    if current_user(request):
        return RedirectResponse("/", status_code=303)
    if not request.cookies.get("adops_2fa"):
        return RedirectResponse("/login", status_code=303)
    settings = get_settings()
    return templates.TemplateResponse(
        request,
        "auth_2fa.html",
        {
            "app_name": settings.app_name,
            "app_tagline": settings.app_tagline,
            "error": error,
        },
    )


@app.post("/login/2fa")
def login_2fa_submit(request: Request, code: str = Form(...)):
    pending = request.cookies.get("adops_2fa")
    uid = consume_pending_2fa(pending or "")
    if not uid:
        return RedirectResponse("/login?error=" + quote("2차 인증이 만료되었습니다. 다시 로그인해 주세요."), status_code=303)
    if not verify_user_totp(uid, code):
        # re-issue pending so user can retry
        new_pending = create_pending_2fa(uid)
        resp = templates.TemplateResponse(
            request,
            "auth_2fa.html",
            {
                "app_name": get_settings().app_name,
                "app_tagline": get_settings().app_tagline,
                "error": "인증 코드가 올바르지 않습니다.",
            },
            status_code=400,
        )
        secure = (get_settings().app_base_url or "").lower().startswith("https")
        resp.set_cookie(
            "adops_2fa",
            new_pending,
            httponly=True,
            samesite="lax",
            secure=secure,
            max_age=600,
            path="/",
        )
        return resp
    token = create_session(uid)
    resp = RedirectResponse("/", status_code=303)
    set_session_cookie(resp, token)
    set_csrf_cookie(resp)
    resp.delete_cookie("adops_2fa", path="/")
    return resp


@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request) -> HTMLResponse:
    if current_user(request):
        return RedirectResponse("/", status_code=303)
    settings = get_settings()
    if not settings.allow_register:
        return _forbidden_page(
            request,
            "현재 신규 가입이 닫혀 있습니다. 관리자에게 계정을 요청하세요.",
        )
    return templates.TemplateResponse(
        request,
        "auth.html",
        {
            "app_name": settings.app_name,
            "title": "회원가입",
            "mode": "register",
            "form_action": "/register",
            "submit_label": "가입하기",
            "error": None,
            "email": "",
        },
    )


@app.post("/register")
def register_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    password2: str = Form(""),
    agree_terms: str | None = Form(None),
    agree_privacy: str | None = Form(None),
):
    if not get_settings().allow_register:
        return _forbidden_page(
            request,
            "현재 신규 가입이 닫혀 있습니다. 관리자에게 계정을 요청하세요.",
        )

    def _register_error(message: str) -> HTMLResponse:
        return templates.TemplateResponse(
            request,
            "auth.html",
            {
                "app_name": get_settings().app_name,
                "title": "회원가입",
                "mode": "register",
                "form_action": "/register",
                "submit_label": "가입하기",
                "error": message,
                "email": email,
                "show_resend_verify": False,
            },
            status_code=400,
        )

    if password != password2:
        return _register_error("비밀번호 확인이 일치하지 않습니다.")
    if agree_terms != "on" or agree_privacy != "on":
        return _register_error("이용약관과 개인정보 처리방침에 동의해 주세요.")
    try:
        user = create_user(email, password)
    except ValueError as exc:
        return _register_error(str(exc))
    ensure_user_task_defaults(int(user["id"]))
    try:
        result = send_verify_email(user_id=int(user["id"]), email=user["email"])
    except Exception:  # noqa: BLE001
        result = {"ok": False}
    if not result.get("ok"):
        return RedirectResponse(
            "/login?resend=1&email="
            + quote(user["email"])
            + "&error="
            + quote("가입은 완료됐지만 인증 메일 발송에 실패했습니다. 아래 버튼으로 다시 보내 주세요."),
            status_code=303,
        )
    return RedirectResponse(
        "/login?resend=1&email="
        + quote(user["email"])
        + "&message="
        + quote("가입되었습니다. 이메일로 보낸 인증 링크를 확인한 뒤 로그인해 주세요."),
        status_code=303,
    )


def _totp_setup_from_cookie(email: str, secret: str | None) -> dict | None:
    if not secret:
        return None
    import base64
    import io

    import pyotp
    import qrcode
    import qrcode.image.svg

    uri = pyotp.TOTP(secret).provisioning_uri(
        name=email, issuer_name=get_settings().app_name or "AdPulse"
    )
    factory = qrcode.image.svg.SvgPathImage
    img = qrcode.make(uri, image_factory=factory, box_size=6)
    buf = io.BytesIO()
    img.save(buf)
    return {
        "secret": secret,
        "qr_data_uri": f"data:image/svg+xml;base64,{base64.b64encode(buf.getvalue()).decode('ascii')}",
    }


def _account_context(
    request: Request,
    user: dict,
    *,
    flash: str | None = None,
    level: str | None = None,
    agent_token_plain: str | None = None,
) -> dict:
    uid = int(user["id"])
    conn_status = connection_status_summary(uid)
    integrations = integration_overview(uid)
    security = get_user_security(uid)
    setup_payload = None
    if not security["totp_enabled"]:
        setup_payload = _totp_setup_from_cookie(
            user["email"], request.cookies.get("adops_totp_setup")
        )
    return {
        "app_name": get_settings().app_name,
        "user": user,
        "security": security,
        "team": team_overview(user_id=uid),
        "totp_setup": setup_payload,
        "flash": flash,
        "flash_level": level or "ok",
        "flash_title": "계정",
        "demo_mode": get_settings().demo_mode,
        "llm_ready": get_settings().llm_configured,
        "email_ready": get_settings().email_configured,
        "google_ready": bool(conn_status["google_ads"]["connected"] or conn_status["google_ads"].get("env_fallback")),
        "meta_ready": bool(conn_status["meta"]["connected"] or conn_status["meta"].get("env_fallback")),
        "integrations": integrations,
        "meta_status": integrations["meta"],
        "connections": conn_status,
        "agent_tokens": list_agent_tokens(uid),
        "agent_token_plain": agent_token_plain,
    }


@app.get("/account", response_class=HTMLResponse)
def account_page(request: Request, flash: str | None = None, level: str | None = None):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    return templates.TemplateResponse(
        request, "account.html", _account_context(request, user, flash=flash, level=level)
    )


@app.post("/account/agent-tokens", response_class=HTMLResponse)
def account_agent_token_create(
    request: Request,
    name: str = Form(""),
    expires_days: int = Form(90),
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    days = expires_days if expires_days in (30, 90, 365) else 90
    try:
        plain, _record = create_agent_token(
            int(user["id"]), name, expires_days=days
        )
    except ValueError as exc:
        return templates.TemplateResponse(
            request,
            "account.html",
            _account_context(request, user, flash=str(exc), level="danger"),
        )
    return templates.TemplateResponse(
        request,
        "account.html",
        _account_context(
            request,
            user,
            flash="에이전트 API 토큰을 만들었습니다. 아래 토큰은 지금 한 번만 보입니다.",
            agent_token_plain=plain,
        ),
    )


@app.post("/account/agent-tokens/{token_id}/revoke")
def account_agent_token_revoke(request: Request, token_id: int):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    if not revoke_agent_token(int(user["id"]), token_id):
        return RedirectResponse(
            "/account?flash="
            + quote("폐기할 토큰을 찾지 못했습니다. 이미 폐기됐거나 내 토큰이 아닙니다.")
            + "&level=danger#agent-api",
            status_code=303,
        )
    return RedirectResponse(
        "/account?flash=" + quote("토큰을 폐기했습니다.") + "&level=ok#agent-api",
        status_code=303,
    )


@app.post("/account/password")
def account_password_submit(
    request: Request,
    current_password: str = Form(...),
    new_password: str = Form(...),
    new_password2: str = Form(...),
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    if new_password != new_password2:
        return RedirectResponse(
            "/account?flash=" + quote("새 비밀번호가 일치하지 않습니다.") + "&level=danger",
            status_code=303,
        )
    try:
        change_password(
            int(user["id"]),
            current_password=current_password,
            new_password=new_password,
        )
    except ValueError as exc:
        return RedirectResponse(
            "/account?flash=" + quote(str(exc)) + "&level=danger",
            status_code=303,
        )
    return RedirectResponse(
        "/account?flash=" + quote("비밀번호를 변경했습니다.") + "&level=ok",
        status_code=303,
    )


@app.post("/account/totp/begin")
def account_totp_begin(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    setup = begin_totp_setup(int(user["id"]))
    resp = RedirectResponse("/account#totp", status_code=303)
    secure = (get_settings().app_base_url or "").lower().startswith("https")
    resp.set_cookie(
        "adops_totp_setup",
        setup["secret"],
        httponly=True,
        samesite="lax",
        secure=secure,
        max_age=600,
        path="/",
    )
    return resp


@app.post("/account/totp/confirm")
def account_totp_confirm(request: Request, code: str = Form(...)):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    try:
        confirm_totp_setup(int(user["id"]), code)
    except ValueError as exc:
        return RedirectResponse(
            "/account?flash=" + quote(str(exc)) + "&level=danger#totp",
            status_code=303,
        )
    resp = RedirectResponse(
        "/account?flash=" + quote("2차 인증을 켰습니다.") + "&level=ok#totp",
        status_code=303,
    )
    resp.delete_cookie("adops_totp_setup", path="/")
    return resp


@app.post("/account/totp/disable")
def account_totp_disable(
    request: Request,
    password: str = Form(...),
    code: str = Form(...),
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    try:
        disable_totp(int(user["id"]), password=password, code=code)
    except ValueError as exc:
        return RedirectResponse(
            "/account?flash=" + quote(str(exc)) + "&level=danger#totp",
            status_code=303,
        )
    return RedirectResponse(
        "/account?flash=" + quote("2차 인증을 껐습니다.") + "&level=ok#totp",
        status_code=303,
    )


@app.post("/account/delete")
def account_delete_submit(
    request: Request,
    password: str = Form(...),
    confirm_delete: str | None = Form(None),
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    if confirm_delete != "on":
        return RedirectResponse(
            "/account?flash=" + quote("탈퇴 동의가 필요합니다.") + "&level=danger#danger",
            status_code=303,
        )
    try:
        delete_user_account(int(user["id"]), password=password)
    except ValueError as exc:
        return RedirectResponse(
            "/account?flash=" + quote(str(exc)) + "&level=danger#danger",
            status_code=303,
        )
    resp = RedirectResponse(
        "/login?message=" + quote("계정이 삭제되었습니다."),
        status_code=303,
    )
    clear_session_cookie(resp)
    return resp


@app.get("/forgot-password", response_class=HTMLResponse)
def forgot_password_page(request: Request):
    if current_user(request):
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse(
        request,
        "forgot_password.html",
        {"app_name": get_settings().app_name, "error": None, "message": None, "email": ""},
    )


@app.post("/forgot-password")
def forgot_password_submit(request: Request, email: str = Form(...)):
    user = get_user_by_email(email)
    # 계정 존재 여부를 드러내지 않음
    message = "해당 이메일이 가입되어 있다면 재설정 메일을 보냈습니다."
    if user:
        try:
            result = send_password_reset_email(user_id=int(user["id"]), email=user["email"])
            if not result.get("ok"):
                import logging

                logging.getLogger("adops.auth").warning(
                    "password reset email not sent to %s: %s",
                    user["email"],
                    result,
                )
        except Exception:  # noqa: BLE001
            import logging

            logging.getLogger("adops.auth").exception(
                "password reset email failed for %s",
                user.get("email"),
            )
    return templates.TemplateResponse(
        request,
        "forgot_password.html",
        {
            "app_name": get_settings().app_name,
            "error": None,
            "message": message,
            "email": email,
        },
    )


@app.get("/reset-password", response_class=HTMLResponse)
def reset_password_page(request: Request, token: str = ""):
    uid = peek_auth_token(token, purpose="reset") if token else None
    return templates.TemplateResponse(
        request,
        "reset_password.html",
        {
            "app_name": get_settings().app_name,
            "token": token,
            "invalid": not bool(uid),
            "error": None,
        },
    )


@app.post("/reset-password")
def reset_password_submit(
    request: Request,
    token: str = Form(...),
    password: str = Form(...),
    password2: str = Form(...),
):
    if password != password2:
        return templates.TemplateResponse(
            request,
            "reset_password.html",
            {
                "app_name": get_settings().app_name,
                "token": token,
                "invalid": False,
                "error": "비밀번호가 서로 다릅니다.",
            },
            status_code=400,
        )
    uid = consume_auth_token(token, purpose="reset")
    if not uid:
        return templates.TemplateResponse(
            request,
            "reset_password.html",
            {
                "app_name": get_settings().app_name,
                "token": token,
                "invalid": True,
                "error": None,
            },
            status_code=400,
        )
    try:
        set_password(uid, password)
    except ValueError as exc:
        return templates.TemplateResponse(
            request,
            "reset_password.html",
            {
                "app_name": get_settings().app_name,
                "token": token,
                "invalid": False,
                "error": str(exc),
            },
            status_code=400,
        )
    mark_email_verified(uid)
    return RedirectResponse(
        "/login?message=" + quote("비밀번호를 변경했습니다. 다시 로그인해 주세요."),
        status_code=303,
    )


@app.get("/verify-email", response_class=HTMLResponse)
def verify_email_page(request: Request, token: str = ""):
    uid = consume_auth_token(token, purpose="verify") if token else None
    if uid:
        mark_email_verified(uid)
        session = create_session(uid)
        dest = "/onboarding/profile" if not is_profile_done(uid) else "/"
        resp = RedirectResponse(dest, status_code=303)
        set_session_cookie(resp, session)
        set_csrf_cookie(resp)
        return resp
    return _forbidden_page(request, "인증 링크가 만료되었거나 올바르지 않습니다.")


@app.post("/verify-email/resend")
def resend_verify_email_form(request: Request, email: str = Form(...)):
    user = get_user_by_email(email)
    sent_ok = True
    if user and not bool(user.get("email_verified")):
        try:
            result = send_verify_email(user_id=int(user["id"]), email=user["email"])
            sent_ok = bool(result.get("ok"))
        except Exception:  # noqa: BLE001
            sent_ok = False
    if not sent_ok:
        return RedirectResponse(
            "/login?resend=1&email="
            + quote(email.strip().lower())
            + "&error="
            + quote("인증 메일 발송에 실패했습니다. 잠시 후 다시 시도해 주세요."),
            status_code=303,
        )
    return RedirectResponse(
        "/login?resend=1&email="
        + quote(email.strip().lower())
        + "&message="
        + quote("인증 메일을 다시 보냈습니다. 받은편지함(스팸함)을 확인해 주세요."),
        status_code=303,
    )


@app.post("/api/verify-email/resend")
def api_resend_verify(user: dict = Depends(_require_user)) -> dict:
    if is_email_verified(int(user["id"])):
        return {"ok": True, "already": True}
    result = send_verify_email(user_id=int(user["id"]), email=user["email"])
    return {"ok": bool(result.get("ok")), "email": result}


@app.post("/logout")
def logout(request: Request):
    from app.services.auth import SESSION_COOKIE, destroy_session

    destroy_session(request.cookies.get(SESSION_COOKIE))
    resp = RedirectResponse("/", status_code=303)
    clear_session_cookie(resp)
    return resp


@app.get("/onboarding/profile", response_class=HTMLResponse)
def onboarding_profile_page(request: Request, error: str | None = None):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    if not user.get("email_verified"):
        return RedirectResponse(
            "/login?error=" + quote("이메일 인증 후 이용해 주세요."),
            status_code=303,
        )
    uid = int(user["id"])
    profile = get_profile(uid)
    opts = profile_options_for_template(profile)
    editing = bool(profile.get("profile_done"))
    board = onboarding_state(uid)
    return templates.TemplateResponse(
        request,
        "onboarding_profile.html",
        {
            "app_name": get_settings().app_name,
            "form_action": "/onboarding/profile",
            "editing": editing,
            "error": error,
            "channel_choice": channel_choice_from_list(profile.get("channels")),
            "onboard_steps": board.get("steps") or [],
            "onboard_current": 1,
            **opts,
        },
    )


@app.post("/onboarding/profile")
def onboarding_profile_submit(
    request: Request,
    business_type: str = Form(...),
    channels: str = Form(...),
    goal: str = Form(...),
    use_recommendations: str | None = Form(None),
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    uid = int(user["id"])
    try:
        save_profile(
            uid,
            business_type=business_type,
            channels=channels,
            goal=goal,
            use_recommendations=(use_recommendations == "on"),
        )
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            "/onboarding/profile?error=" + quote(str(exc)[:160]),
            status_code=303,
        )
    return RedirectResponse("/connections?onboarding=1", status_code=303)


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    user = current_user(request)
    if not user:
        settings = get_settings()
        seat_limit = max(1, int(settings.open_beta_seat_limit or 100))
        seat_used = count_users()
        seats_left = max(0, seat_limit - seat_used)
        # 잔여 좌석 노출은 약 20% 이하부터 (희소성 메시지)
        show_remaining = seats_left > 0 and seats_left <= max(1, int(seat_limit * 0.2))
        return templates.TemplateResponse(
            request,
            "landing.html",
            {
                "app_name": settings.app_name,
                "app_tagline": settings.app_tagline,
                "support_email": settings.support_email,
                "allow_register": settings.allow_register,
                "start_href": "/register" if settings.allow_register else "/login",
                "beta_seat_limit": seat_limit,
                "beta_seat_used": seat_used,
                "beta_seats_left": seats_left,
                "beta_full": seats_left <= 0,
                "beta_show_remaining": show_remaining,
            },
        )
    uid = int(user["id"])
    if not is_profile_done(uid):
        return RedirectResponse("/onboarding/profile", status_code=303)
    integrations = integration_overview(uid)
    selected_date = date.today() - timedelta(days=1)
    metrics_end = selected_date
    metrics_start = metrics_end - timedelta(days=2)
    selected_metrics = enrich_metrics_rows(
        get_metrics_between(
            metrics_start.isoformat(),
            metrics_end.isoformat(),
            user_id=uid,
        )
    )
    metrics_kpi = {
        "spend": sum(float(m.get("spend") or 0) for m in selected_metrics),
        "impressions": sum(int(m.get("impressions") or 0) for m in selected_metrics),
        "clicks": sum(int(m.get("clicks") or 0) for m in selected_metrics),
        "installs": sum(float(m.get("installs") or 0) for m in selected_metrics),
        "conversions": sum(float(m.get("conversions") or 0) for m in selected_metrics),
        "conversion_value": sum(float(m.get("conversion_value") or 0) for m in selected_metrics),
    }
    installs = metrics_kpi["installs"]
    metrics_kpi["cpi"] = (
        metrics_kpi["spend"] / installs if installs else None
    )
    today = date.today()
    ensure_user_task_defaults(uid)
    task_calendar = calendar_month(today.year, today.month, user_id=uid)
    active_ads = get_active_ads(user_id=uid)
    conn_status = connection_status_summary(uid)
    stickies = ensure_default_sticky(user_id=uid)
    categories = ensure_default_categories(user_id=uid)
    team_info = team_overview(user_id=uid)
    board = onboarding_state(uid)
    profile = get_profile(uid)
    running_count = len(active_ads.get("items") or []) if active_ads else 0
    focus_cards = dashboard_metric_cards(profile, metrics_kpi, running_count=running_count)
    active_cols = active_ads_columns(profile)
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "app_name": get_settings().app_name,
            "user": user,
            "demo_mode": get_settings().demo_mode,
            "metrics": selected_metrics,
            "metrics_kpi": metrics_kpi,
            "focus_cards": focus_cards,
            "active_ads_columns": active_cols,
            "format_active_ad_metric": format_active_ad_metric,
            "business_profile": profile,
            "selected_metric_date": selected_date.isoformat(),
            "metrics_start": metrics_start.isoformat(),
            "metrics_end": metrics_end.isoformat(),
            "active_ads": active_ads,
            "tasks": list_tasks("open", user_id=uid),
            "task_calendar": task_calendar,
            "stickies": stickies,
            "categories": categories,
            "team": team_info,
            "onboarding": board,
            "email_verified": is_email_verified(uid),
            "expenses": monthly_expense_summary(user_id=uid),
            "chat": recent_chat(12, user_id=uid),
            "llm_ready": get_settings().llm_configured,
            "email_ready": get_settings().email_configured,
            "google_ready": bool(conn_status["google_ads"]["connected"] or conn_status["google_ads"].get("env_fallback")),
            "meta_ready": bool(conn_status["meta"]["connected"] or conn_status["meta"].get("env_fallback")),
            "integrations": integrations,
            "meta_status": integrations["meta"],
            "meta_app_ready": get_settings().meta_app_credentials_ready,
            "connections": conn_status,
        },
    )


@app.get("/api/active-ads")
def api_active_ads(
    request: Request,
    refresh: bool = False,
    user: dict = Depends(_require_user),
) -> dict:
    return get_active_ads(force_refresh=refresh, user_id=int(user["id"]))


@app.get("/api/active-ads/adsets")
def api_active_adsets(
    request: Request,
    platform: str = Query(...),
    campaign_id: str = Query(...),
    account_id: str | None = Query(default=None),
    metric_date: str | None = Query(default=None, alias="date"),
    user: dict = Depends(_require_user),
) -> dict:
    return get_campaign_adsets(
        platform=platform,
        campaign_id=campaign_id,
        account_id=account_id,
        metric_date=metric_date,
        user_id=int(user["id"]),
    )


@app.get("/api/health")
def health() -> dict:
    settings = get_settings()
    return {
        "ok": True,
        "demo_mode": settings.demo_mode,
        "llm": settings.llm_configured,
        "email": settings.email_configured,
        "google_ads": settings.google_ads_configured,
        "meta": settings.meta_configured,
        "x_ads": settings.x_configured,
        "tiktok_ads": settings.tiktok_configured,
    }


@app.get("/api/integrations/status")
def api_integrations_status(user: dict = Depends(_require_user)) -> dict:
    overview = integration_overview(int(user["id"]))
    overview["connections"] = connection_status_summary(int(user["id"]))
    return overview


@app.post("/api/integrations/meta/extend")
def api_meta_extend(
    payload: MetaExtendRequest | None = None,
    user: dict = Depends(_require_user),
) -> dict:
    short = payload.short_token if payload else None
    return extend_meta_token(short, user_id=int(user["id"]))


@app.post("/api/chat")
def api_chat(
    payload: ChatRequest,
    user: dict = Depends(_require_user),
) -> dict:
    return ask(
        payload.question,
        refresh_metrics=payload.refresh_metrics,
        user_id=int(user["id"]),
    )


@app.post("/api/report/run")
def api_run_report(
    send: bool = False,
    user: dict = Depends(_require_user),
) -> dict:
    return run_daily_report(send=send, user_id=int(user["id"]))


@app.get("/ads-library", response_class=HTMLResponse)
def ads_library_page(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    uid = int(user["id"])
    conn_status = connection_status_summary(uid)
    integrations = integration_overview(uid)
    return templates.TemplateResponse(
        request,
        "ads_library.html",
        {
            "app_name": get_settings().app_name,
            "user": user,
            "team": team_overview(user_id=uid),
            "demo_mode": get_settings().demo_mode,
            "llm_ready": get_settings().llm_configured,
            "email_ready": get_settings().email_configured,
            "google_ready": bool(conn_status["google_ads"]["connected"] or conn_status["google_ads"].get("env_fallback")),
            "meta_ready": bool(conn_status["meta"]["connected"] or conn_status["meta"].get("env_fallback")),
            "integrations": integrations,
            "meta_status": integrations["meta"],
            "connections": conn_status,
        },
    )


@app.get("/reports", response_class=HTMLResponse)
def reports_page(
    request: Request,
    year: int | None = None,
    month: int | None = None,
    flash: str | None = None,
    level: str | None = None,
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    if year is None or month is None:
        year, month = previous_month()
    month = max(1, min(12, int(month)))
    year = int(year)
    report = build_monthly_report(
        year, month, ensure_data=False, user_id=int(user["id"])
    )
    if month == 1:
        prev_year, prev_month = year - 1, 12
    else:
        prev_year, prev_month = year, month - 1
    if month == 12:
        next_year, next_month = year + 1, 1
    else:
        next_year, next_month = year, month + 1
    uid = int(user["id"])
    recipients = list_report_recipients(user_id=uid)
    conn_status = connection_status_summary(uid)
    integrations = integration_overview(uid)
    board = onboarding_state(uid)
    return templates.TemplateResponse(
        request,
        "reports.html",
        {
            "app_name": get_settings().app_name,
            "user": user,
            "report": report,
            "history": list_monthly_report_records(12),
            "prev_year": prev_year,
            "prev_month": prev_month,
            "next_year": next_year,
            "next_month": next_month,
            "export_sections": [
                {"key": k, "label": SECTION_LABELS[k]} for k in SECTION_KEYS
            ],
            "flash": flash,
            "flash_level": level or "ok",
            "report_recipients": recipients,
            "smtp_ready": get_settings().smtp_configured,
            "slack_webhook": slack_webhook_status(user_id=uid),
            "slack_oauth_ready": get_settings().slack_oauth_ready,
            "team": team_overview(user_id=uid),
            "demo_mode": get_settings().demo_mode,
            "llm_ready": get_settings().llm_configured,
            "email_ready": get_settings().email_configured,
            "google_ready": bool(conn_status["google_ads"]["connected"] or conn_status["google_ads"].get("env_fallback")),
            "meta_ready": bool(conn_status["meta"]["connected"] or conn_status["meta"].get("env_fallback")),
            "integrations": integrations,
            "meta_status": integrations["meta"],
            "connections": conn_status,
            "onboarding": board,
        },
    )


@app.post("/reports/refresh")
def reports_refresh(
    request: Request,
    year: int = Form(...),
    month: int = Form(...),
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    report = build_monthly_report(
        int(year),
        int(month),
        ensure_data=True,
        force_insights=False,
        user_id=int(user["id"]),
    )
    err_n = len(report.get("collect_errors") or [])
    msg = f"{year}-{month:02d} 데이터 채움"
    if err_n:
        msg += f" (경고 {err_n}건)"
    return RedirectResponse(
        f"/reports?year={year}&month={month}&flash={quote(msg)}&level=ok",
        status_code=303,
    )


@app.post("/reports/insights")
def reports_insights(
    request: Request,
    year: int = Form(...),
    month: int = Form(...),
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    build_monthly_report(
        int(year),
        int(month),
        ensure_data=False,
        force_insights=True,
        user_id=int(user["id"]),
    )
    return RedirectResponse(
        f"/reports?year={year}&month={month}&flash={quote('AI 요약을 갱신했습니다')}&level=ok",
        status_code=303,
    )


@app.post("/reports/email")
def reports_email(
    request: Request,
    year: int = Form(...),
    month: int = Form(...),
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    result = run_monthly_report(
        year=int(year),
        month=int(month),
        send=True,
        ensure_data=True,
        user_id=int(user["id"]),
    )
    email = result.get("email") or {}
    if email.get("ok"):
        n = len(email.get("recipients") or [])
        msg = f"월간 리포트 메일을 보냈습니다 ({n}명)"
        level = "ok"
    else:
        msg = f"메일 실패: {email.get('reason') or email.get('error') or 'unknown'}"[:120]
        level = "danger"
    return RedirectResponse(
        f"/reports?year={year}&month={month}&flash={quote(msg)}&level={level}",
        status_code=303,
    )


@app.get("/reports/export.xlsx")
def reports_export_xlsx(
    request: Request,
    year: int | None = None,
    month: int | None = None,
    sections: str | None = None,
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    if year is None or month is None:
        year, month = previous_month()
    chosen = parse_sections(sections)
    report = build_monthly_report(
        int(year), int(month), ensure_data=False, user_id=int(user["id"])
    )
    payload = build_report_xlsx(report, sections=chosen)
    filename = f"adpulse-report-{report['year_month']}.xlsx"
    return Response(
        content=payload,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/reports/export.pdf")
def reports_export_pdf(
    request: Request,
    year: int | None = None,
    month: int | None = None,
    sections: str | None = None,
):
    from app.services.report_export import parse_sections

    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    if year is None or month is None:
        year, month = previous_month()
    chosen = parse_sections(sections)
    report = build_monthly_report(
        int(year), int(month), ensure_data=False, user_id=int(user["id"])
    )
    try:
        payload = build_report_pdf(
            report, app_name=get_settings().app_name, sections=chosen
        )
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/reports?year={int(year)}&month={int(month)}"
            f"&flash={quote('PDF 생성 실패: ' + str(exc)[:120])}&level=danger",
            status_code=303,
        )
    filename = f"adpulse-report-{report['year_month']}.pdf"
    return Response(
        content=payload,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/reports/recipients/add")
def reports_recipients_add(
    request: Request,
    email: str = Form(...),
    year: int = Form(...),
    month: int = Form(...),
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    try:
        add_report_recipient(user_id=int(user["id"]), email=email)
        msg = "수신자를 추가했습니다"
        level = "ok"
    except ValueError as exc:
        msg = str(exc)
        level = "danger"
    except Exception:
        msg = "이미 등록된 이메일이거나 추가에 실패했습니다"
        level = "danger"
    return RedirectResponse(
        f"/reports?year={year}&month={month}&flash={quote(msg)}&level={level}",
        status_code=303,
    )


@app.post("/reports/recipients/delete")
def reports_recipients_delete(
    request: Request,
    recipient_id: int = Form(...),
    year: int = Form(...),
    month: int = Form(...),
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    ok = delete_report_recipient(user_id=int(user["id"]), recipient_id=int(recipient_id))
    msg = "수신자를 삭제했습니다" if ok else "삭제할 수신자를 찾지 못했습니다"
    level = "ok" if ok else "danger"
    return RedirectResponse(
        f"/reports?year={year}&month={month}&flash={quote(msg)}&level={level}",
        status_code=303,
    )


@app.get("/oauth/slack/start")
def oauth_slack_start(
    request: Request,
    year: int | None = None,
    month: int | None = None,
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    settings = get_settings()
    report_qs = ""
    if year and month:
        report_qs = f"?year={int(year)}&month={int(month)}&"
    else:
        report_qs = "?"
    if not settings.slack_oauth_ready:
        return RedirectResponse(
            f"/reports{report_qs}flash={quote('Slack 연결 준비가 아직 끝나지 않았습니다.')}&level=danger",
            status_code=303,
        )
    base_url = _request_oauth_base_url(request)
    payload: dict = {"base_url": base_url}
    if year:
        payload["year"] = int(year)
    if month:
        payload["month"] = int(month)
    state = save_oauth_state(int(user["id"]), "slack", payload)
    try:
        url = slack_authorize_url(state, settings, base_url=base_url)
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/reports{report_qs}flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    return RedirectResponse(url, status_code=302)


@app.get("/oauth/slack/callback")
def oauth_slack_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    def _reports_redirect(msg: str, level: str, payload: dict | None = None) -> RedirectResponse:
        year = (payload or {}).get("year")
        month = (payload or {}).get("month")
        qs = f"flash={quote(msg)}&level={level}"
        if year and month:
            qs = f"year={int(year)}&month={int(month)}&{qs}"
        return RedirectResponse(f"/reports?{qs}", status_code=303)

    if error:
        payload = None
        if state:
            consumed_cancel = consume_oauth_state(state, "slack")
            if consumed_cancel:
                payload = consumed_cancel[1]
        return _reports_redirect("Slack 연결을 취소했습니다.", "warn", payload)
    if not code or not state:
        return _reports_redirect("Slack 콜백 정보가 없습니다.", "danger")
    consumed = consume_oauth_state(state, "slack")
    if not consumed:
        return _reports_redirect(
            "Slack 연결 세션이 만료되었거나 이미 사용되었습니다. 다시 연결해 주세요.",
            "danger",
        )
    user_id, oauth_payload = consumed
    try:
        exchanged = exchange_slack_code(
            code,
            base_url=oauth_payload.get("base_url") or _request_oauth_base_url(request),
        )
        save_slack_webhook(
            user_id=user_id,
            webhook_url=exchanged["webhook_url"],
            channel_name=exchanged.get("channel_name") or "",
            team_name=exchanged.get("team_name") or "",
            team_id=exchanged.get("team_id") or "",
        )
    except Exception as exc:  # noqa: BLE001
        return _reports_redirect(f"Slack 연동 실패: {str(exc)[:100]}", "danger", oauth_payload)

    channel = exchanged.get("channel_name") or "선택한 채널"
    ping = post_slack_text(
        webhook_url=exchanged["webhook_url"],
        text=(
            f"*{get_settings().app_name}* Slack 알림이 연결되었습니다. "
            "이상징후·광고 시작/종료 알림이 이 채널로 옵니다."
        ),
    )
    if ping.get("ok"):
        return _reports_redirect(f"Slack {channel} 채널에 연결했습니다.", "ok", oauth_payload)
    return _reports_redirect(
        f"Slack {channel} 채널은 저장했지만 확인 메시지 전송에 실패했습니다.",
        "warn",
        oauth_payload,
    )


@app.post("/reports/slack/clear")
def reports_slack_clear(
    request: Request,
    year: int = Form(...),
    month: int = Form(...),
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    ok = clear_slack_webhook(user_id=int(user["id"]))
    msg = "Slack 연결을 해제했습니다" if ok else "연결된 Slack이 없습니다"
    level = "ok" if ok else "danger"
    return RedirectResponse(
        f"/reports?year={year}&month={month}&flash={quote(msg)}&level={level}",
        status_code=303,
    )


@app.post("/api/report/monthly")
def api_run_monthly_report(
    year: int | None = None,
    month: int | None = None,
    send: bool = False,
    user: dict = Depends(_require_user),
) -> dict:
    return run_monthly_report(
        year=year,
        month=month,
        send=send,
        ensure_data=True,
        user_id=int(user["id"]),
    )


def _metrics_payload(
    uid: int,
    *,
    metric_date: str | None = None,
    start: str | None = None,
    end: str | None = None,
    days: int = 3,
) -> dict:
    if start and end:
        start_day = _parse_metric_date(start)
        end_day = _parse_metric_date(end)
        if end_day < start_day:
            start_day, end_day = end_day, start_day
        items = enrich_metrics_rows(
            get_metrics_between(
                start_day.isoformat(), end_day.isoformat(), user_id=uid
            )
        )
        return {
            "mode": "range",
            "start": start_day.isoformat(),
            "end": end_day.isoformat(),
            "metric_date": f"{start_day.isoformat()} ~ {end_day.isoformat()}",
            "items": items,
            "source": "cache",
        }
    if metric_date:
        day = _parse_metric_date(metric_date)
        items = enrich_metrics_rows(
            get_metrics_by_date(day.isoformat(), user_id=uid)
        )
        return {
            "mode": "day",
            "metric_date": day.isoformat(),
            "start": day.isoformat(),
            "end": day.isoformat(),
            "items": items,
            "source": "cache",
        }
    end_day = date.today() - timedelta(days=1)
    start_day = end_day - timedelta(days=days - 1)
    items = enrich_metrics_rows(
        get_metrics_between(
            start_day.isoformat(), end_day.isoformat(), user_id=uid
        )
    )
    return {
        "mode": "recent",
        "days": days,
        "start": start_day.isoformat(),
        "end": end_day.isoformat(),
        "metric_date": f"최근 {days}일 ({start_day.isoformat()} ~ {end_day.isoformat()})",
        "items": items,
        "source": "cache",
    }


@app.get("/api/metrics")
def api_metrics(
    metric_date: str | None = Query(default=None, alias="date"),
    start: str | None = Query(default=None),
    end: str | None = Query(default=None),
    days: int = Query(default=3, ge=1, le=90),
    user: dict = Depends(_require_user),
) -> dict:
    return _metrics_payload(
        int(user["id"]), metric_date=metric_date, start=start, end=end, days=days
    )


# --- Agent API v1 (read-only, Bearer token) ---


@app.get("/api/v1/agent/connections")
def api_agent_connections(user: dict = Depends(require_agent_user)) -> dict:
    summary = connection_status_summary(int(user["id"]))
    platforms = {}
    for key, value in summary.items():
        if not isinstance(value, dict) or "status" not in value:
            continue
        platforms[key] = {
            "connected": bool(value.get("connected")),
            "status": value.get("status"),
            "needs_reconnect": bool(value.get("needs_reconnect")),
            "account_ids": value.get("account_ids") or [],
            "labels": [
                c.get("label") for c in (value.get("connections") or []) if c.get("label")
            ],
        }
    return {"demo_mode": get_settings().demo_mode, "platforms": platforms}


@app.get("/api/v1/agent/metrics")
def api_agent_metrics(
    metric_date: str | None = Query(default=None, alias="date"),
    start: str | None = Query(default=None),
    end: str | None = Query(default=None),
    days: int = Query(default=7, ge=1, le=90),
    limit: int = Query(default=500, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    user: dict = Depends(require_agent_user),
) -> dict:
    payload = _metrics_payload(
        int(user["id"]), metric_date=metric_date, start=start, end=end, days=days
    )
    items = payload.get("items") or []
    payload["total"] = len(items)
    payload["limit"] = limit
    payload["offset"] = offset
    payload["items"] = items[offset : offset + limit]
    for item in payload["items"]:
        item.pop("raw_json", None)
        item.pop("user_id", None)
    payload["demo_mode"] = get_settings().demo_mode
    return payload


@app.get("/api/v1/agent/active-ads")
def api_agent_active_ads(
    refresh: bool = False,
    user: dict = Depends(require_agent_user),
) -> dict:
    payload = get_active_ads(force_refresh=refresh, user_id=int(user["id"]))
    if isinstance(payload, dict):
        payload.setdefault("demo_mode", get_settings().demo_mode)
    return payload


@app.get("/api/v1/agent/summary")
def api_agent_summary(
    days: int = Query(default=7, ge=1, le=90),
    user: dict = Depends(require_agent_user),
) -> dict:
    uid = int(user["id"])
    end_day = date.today() - timedelta(days=1)
    start_day = end_day - timedelta(days=days - 1)
    rows = get_metrics_between(
        start_day.isoformat(), end_day.isoformat(), user_id=uid
    )
    by_platform: dict[str, dict] = {}
    for row in rows:
        platform = str(row.get("platform") or "unknown")
        agg = by_platform.setdefault(
            platform,
            {
                "platform": platform,
                "spend": 0.0,
                "impressions": 0,
                "clicks": 0,
                "conversions": 0.0,
                "conversion_value": 0.0,
            },
        )
        agg["spend"] += float(row.get("spend") or 0)
        agg["impressions"] += int(row.get("impressions") or 0)
        agg["clicks"] += int(row.get("clicks") or 0)
        agg["conversions"] += float(row.get("conversions") or 0)
        agg["conversion_value"] += float(row.get("conversion_value") or 0)
    platforms = []
    for agg in by_platform.values():
        agg["ctr"] = (
            round(agg["clicks"] / agg["impressions"] * 100, 2)
            if agg["impressions"]
            else None
        )
        agg["cpc"] = round(agg["spend"] / agg["clicks"], 2) if agg["clicks"] else None
        agg["spend"] = round(agg["spend"], 2)
        agg["conversion_value"] = round(agg["conversion_value"], 2)
        platforms.append(agg)
    platforms.sort(key=lambda a: a["spend"], reverse=True)
    return {
        "start": start_day.isoformat(),
        "end": end_day.isoformat(),
        "days": days,
        "platforms": platforms,
        "total_spend": round(sum(a["spend"] for a in platforms), 2),
        "demo_mode": get_settings().demo_mode,
        "source": "cache",
    }


# --- MCP server (read-only tools, same Bearer token as agent API) ---


@app.post("/mcp")
async def mcp_endpoint(
    request: Request,
    user: dict = Depends(require_agent_user),
):
    from app.services.mcp_server import handle_mcp_message

    try:
        message = await request.json()
    except Exception:  # noqa: BLE001
        return JSONResponse(
            {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            },
            status_code=400,
        )

    def _days(args: dict) -> int:
        try:
            return max(1, min(90, int(args.get("days") or 7)))
        except (TypeError, ValueError):
            return 7

    handlers = {
        "get_summary": lambda args: api_agent_summary(days=_days(args), user=user),
        "get_metrics": lambda args: api_agent_metrics(
            metric_date=None,
            start=args.get("start") or None,
            end=args.get("end") or None,
            days=_days(args),
            limit=500,
            offset=0,
            user=user,
        ),
        "get_active_ads": lambda args: api_agent_active_ads(
            refresh=args.get("refresh") is True, user=user
        ),
        "get_connections_status": lambda args: api_agent_connections(user=user),
    }
    response = handle_mcp_message(message, handlers)
    if response is None:
        return Response(status_code=202)
    return JSONResponse(response)


@app.get("/mcp")
def mcp_get_not_supported(user: dict = Depends(require_agent_user)) -> JSONResponse:
    # Streamable HTTP servers may refuse the optional SSE stream.
    return JSONResponse(
        {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32000, "message": "SSE stream not supported; use POST."},
        },
        status_code=405,
    )


@app.post("/api/metrics/refresh")
def api_metrics_refresh(
    metric_date: str | None = Query(default=None, alias="date"),
    start: str | None = Query(default=None),
    end: str | None = Query(default=None),
    user: dict = Depends(_require_user),
) -> dict:
    uid = int(user["id"])
    if start and end:
        start_day = _parse_metric_date(start)
        end_day = _parse_metric_date(end)
        if end_day < start_day:
            start_day, end_day = end_day, start_day
        if (end_day - start_day).days > 30:
            end_day = start_day + timedelta(days=30)
        errors: list[str] = []
        cursor = start_day
        any_ok = False
        while cursor <= end_day:
            collected = collect_all_metrics(cursor, user_id=uid)
            errs = list(getattr(collected, "errors", []) or [])
            if errs:
                errors.extend([f"{cursor.isoformat()}: {e}" for e in errs])
            if collected:
                any_ok = True
            cursor += timedelta(days=1)
        cached = enrich_metrics_rows(
            get_metrics_between(
                start_day.isoformat(), end_day.isoformat(), user_id=uid
            )
        )
        return {
            "mode": "range",
            "start": start_day.isoformat(),
            "end": end_day.isoformat(),
            "metric_date": f"{start_day.isoformat()} ~ {end_day.isoformat()}",
            "items": cached,
            "source": "live" if any_ok else "cache",
            "errors": errors,
            "ok": not errors or bool(cached),
        }

    day = _parse_metric_date(metric_date)
    items = collect_all_metrics(day, user_id=uid)
    errors = list(getattr(items, "errors", []) or [])
    cached = enrich_metrics_rows(
        get_metrics_by_date(day.isoformat(), user_id=uid)
    )
    return {
        "mode": "day",
        "metric_date": day.isoformat(),
        "start": day.isoformat(),
        "end": day.isoformat(),
        "items": cached or [m.to_dict() for m in items],
        "source": "live" if items else "cache",
        "errors": errors,
        "ok": not errors or bool(items),
    }


@app.get("/api/tasks")
def api_tasks(user: dict = Depends(_require_user)) -> dict:
    return {"items": list_tasks("open", user_id=int(user["id"]))}


@app.get("/api/tasks/calendar")
def api_tasks_calendar(
    year: int | None = None,
    month: int | None = None,
    user: dict = Depends(_require_user),
) -> dict:
    return calendar_month(year, month, user_id=int(user["id"]))


@app.put("/api/tasks/reorder")
def api_reorder_tasks(
    payload: ReorderIdsRequest,
    user: dict = Depends(_require_user),
) -> dict:
    return reorder_tasks(
        user_id=int(user["id"]),
        ordered_ids=payload.ordered_ids or [],
    )


@app.post("/api/tasks")
def api_create_task(
    payload: TaskRequest,
    user: dict = Depends(_require_user),
) -> dict:
    try:
        task = create_task(
            title=payload.title,
            category=payload.category,
            due_date=payload.due_date,
            amount=payload.amount,
            notes=payload.notes,
            recurrence=payload.recurrence,
            recur_day=payload.recur_day,
            recur_weekday=payload.recur_weekday,
            recur_weekdays=payload.recur_weekdays,
            active_from=payload.active_from,
            active_until=payload.active_until,
            visibility=payload.visibility,
            user_id=int(user["id"]),
        )
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return task


@app.get("/api/tasks/{task_id}")
def api_get_task(task_id: int, user: dict = Depends(_require_user)) -> dict:
    task = get_task(task_id, user_id=int(user["id"]))
    if not task:
        return {"ok": False, "error": "할 일을 찾을 수 없습니다."}
    return {"ok": True, "item": task}


@app.put("/api/tasks/{task_id}")
def api_update_task(
    task_id: int,
    payload: TaskRequest,
    user: dict = Depends(_require_user),
) -> dict:
    try:
        task = update_task(
            task_id,
            user_id=int(user["id"]),
            title=payload.title,
            category=payload.category,
            due_date=payload.due_date,
            amount=payload.amount,
            notes=payload.notes,
            recurrence=payload.recurrence,
            recur_day=payload.recur_day,
            recur_weekday=payload.recur_weekday,
            recur_weekdays=payload.recur_weekdays,
            active_from=payload.active_from,
            active_until=payload.active_until,
            visibility=payload.visibility,
        )
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    if not task:
        return {"ok": False, "error": "할 일을 찾을 수 없습니다."}
    return {"ok": True, "item": task}


@app.delete("/api/tasks/{task_id}")
def api_delete_task(task_id: int, user: dict = Depends(_require_user)) -> dict:
    ok = delete_task(task_id, user_id=int(user["id"]))
    return {"ok": ok}


@app.post("/api/tasks/{task_id}/done")
def api_complete_task(
    task_id: int,
    payload: TaskCompleteRequest | None = None,
    user: dict = Depends(_require_user),
) -> dict:
    occurrence = payload.occurrence_date if payload else None
    try:
        task = complete_task(
            task_id,
            occurrence_date=occurrence,
            user_id=int(user["id"]),
        )
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "item": task}


@app.post("/api/tasks/{task_id}/toggle")
def api_toggle_task(
    task_id: int,
    payload: TaskToggleRequest,
    user: dict = Depends(_require_user),
) -> dict:
    try:
        task = set_task_done(
            task_id,
            done=bool(payload.done),
            occurrence_date=payload.occurrence_date,
            user_id=int(user["id"]),
        )
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    if not task:
        return {"ok": False, "error": "할 일을 찾을 수 없습니다."}
    return {"ok": True, "item": task}


@app.patch("/api/tasks/{task_id}/title")
def api_patch_task_title(
    task_id: int,
    payload: TaskTitleRequest,
    user: dict = Depends(_require_user),
) -> dict:
    title = payload.title.strip()
    if not title:
        return {"ok": False, "error": "제목을 입력하세요."}
    try:
        task = update_task(task_id, user_id=int(user["id"]), title=title)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    if not task:
        return {"ok": False, "error": "할 일을 찾을 수 없습니다."}
    return {"ok": True, "item": task}


@app.get("/api/stickies")
def api_list_stickies(user: dict = Depends(_require_user)) -> dict:
    return {"ok": True, "items": list_sticky_notes(user_id=int(user["id"]))}


@app.put("/api/stickies/reorder")
def api_reorder_stickies(
    payload: ReorderIdsRequest,
    user: dict = Depends(_require_user),
) -> dict:
    items = reorder_sticky_notes(
        user_id=int(user["id"]),
        ordered_ids=payload.ordered_ids or [],
    )
    return {"ok": True, "items": items}


@app.post("/api/stickies")
def api_create_sticky(
    payload: StickyCreateRequest,
    user: dict = Depends(_require_user),
) -> dict:
    note = create_sticky_note(
        user_id=int(user["id"]),
        body=payload.body,
        color=payload.color,
    )
    return {"ok": True, "item": note}


@app.patch("/api/stickies/{note_id}")
def api_update_sticky(
    note_id: int,
    payload: StickyUpdateRequest,
    user: dict = Depends(_require_user),
) -> dict:
    note = update_sticky_note(
        note_id,
        user_id=int(user["id"]),
        body=payload.body,
        color=payload.color,
    )
    if not note:
        return {"ok": False, "error": "메모를 찾을 수 없습니다."}
    return {"ok": True, "item": note}


@app.delete("/api/stickies/{note_id}")
def api_delete_sticky(note_id: int, user: dict = Depends(_require_user)) -> dict:
    ok = delete_sticky_note(note_id, user_id=int(user["id"]))
    return {"ok": ok}


@app.get("/api/team")
def api_team(user: dict = Depends(_require_user)) -> dict:
    return {"ok": True, **team_overview(user_id=int(user["id"]))}


@app.post("/api/team")
def api_create_team_endpoint(
    payload: TeamCreateRequest,
    user: dict = Depends(_require_user),
) -> dict:
    try:
        team = create_team(user_id=int(user["id"]), name=payload.name)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "team": team, **team_overview(user_id=int(user["id"]))}


@app.post("/api/team/join")
def api_join_team_endpoint(
    payload: TeamJoinRequest,
    user: dict = Depends(_require_user),
) -> dict:
    try:
        team = join_team(user_id=int(user["id"]), invite_code=payload.invite_code)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "team": team, **team_overview(user_id=int(user["id"]))}


@app.post("/api/team/leave")
def api_leave_team_endpoint(user: dict = Depends(_require_user)) -> dict:
    active = get_active_team(user_id=int(user["id"]))
    if not active:
        return {"ok": False, "error": "참가 중인 팀이 없습니다."}
    ok = leave_team(user_id=int(user["id"]), team_id=int(active["id"]))
    return {"ok": ok, **team_overview(user_id=int(user["id"]))}


@app.post("/api/team/activate/{team_id}")
def api_activate_team(team_id: int, user: dict = Depends(_require_user)) -> dict:
    try:
        set_active_team(user_id=int(user["id"]), team_id=team_id)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, **team_overview(user_id=int(user["id"]))}


@app.get("/api/categories")
def api_list_categories(user: dict = Depends(_require_user)) -> dict:
    return {"ok": True, "items": ensure_default_categories(user_id=int(user["id"]))}


@app.post("/api/categories")
def api_create_category(
    payload: CategoryCreateRequest,
    user: dict = Depends(_require_user),
) -> dict:
    try:
        item = create_category(user_id=int(user["id"]), label=payload.label)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "item": item}


@app.patch("/api/categories/{category_id}")
def api_update_category(
    category_id: int,
    payload: CategoryUpdateRequest,
    user: dict = Depends(_require_user),
) -> dict:
    try:
        item = update_category(
            category_id, user_id=int(user["id"]), label=payload.label
        )
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    if not item:
        return {"ok": False, "error": "카테고리를 찾을 수 없습니다."}
    return {"ok": True, "item": item}


@app.delete("/api/categories/{category_id}")
def api_delete_category(
    category_id: int, user: dict = Depends(_require_user)
) -> dict:
    try:
        ok = delete_category(category_id, user_id=int(user["id"]))
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": ok}


@app.get("/api/expenses")
def api_expenses(
    year_month: str | None = None,
    user: dict = Depends(_require_user),
) -> dict:
    uid = int(user["id"])
    return {
        "summary": monthly_expense_summary(year_month, user_id=uid),
        "items": list_expenses(year_month, user_id=uid),
    }


@app.post("/api/expenses")
def api_add_expense(
    payload: ExpenseRequest,
    user: dict = Depends(_require_user),
) -> dict:
    return add_expense(
        amount=payload.amount,
        category=payload.category,
        vendor=payload.vendor,
        notes=payload.notes,
        spent_on=payload.spent_on,
        user_id=int(user["id"]),
    )


@app.post("/ui/tasks")
def ui_create_task(
    request: Request,
    title: str = Form(...),
    category: str = Form("schedule"),
    due_date: str | None = Form(None),
    recurrence: str = Form("none"),
    recur_day: str | None = Form(None),
    recur_weekday: str | None = Form(None),
    active_from: str | None = Form(None),
    active_until: str | None = Form(None),
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    day_val = None
    if recur_day and str(recur_day).strip():
        day_val = int(recur_day)
    weekday_val = None
    if recur_weekday is not None and str(recur_weekday).strip() != "":
        weekday_val = int(recur_weekday)
    create_task(
        title=title,
        category=category,
        due_date=due_date or None,
        recurrence=recurrence or "none",
        recur_day=day_val,
        recur_weekday=weekday_val,
        active_from=active_from or None,
        active_until=active_until or None,
        user_id=int(user["id"]),
    )
    return RedirectResponse("/", status_code=303)


@app.post("/ui/expenses")
def ui_add_expense(
    request: Request,
    amount: float = Form(...),
    category: str = Form("misc"),
    vendor: str | None = Form(None),
    notes: str | None = Form(None),
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    add_expense(
        amount=amount,
        category=category,
        vendor=vendor,
        notes=notes,
        user_id=int(user["id"]),
    )
    return RedirectResponse("/", status_code=303)


def _request_oauth_base_url(request: Request) -> str:
    """로컬에서 연동하면 localhost로 콜백되게 함. 배포 주소와 섞이면 state 만료/연동 불일치가 남."""
    host = (request.headers.get("host") or "").lower()
    if "localhost" in host or host.startswith("127.0.0.1"):
        scheme = request.url.scheme or "http"
        return f"{scheme}://{request.headers.get('host')}".rstrip("/")
    return (get_settings().app_base_url or "http://localhost:8000").rstrip("/")


def _oauth_state_expired_flash(provider: str) -> str:
    if provider == "gsc":
        label = "Search Console"
    elif provider == "ga4":
        label = "GA4"
    elif provider == "x":
        label = "X Ads"
    elif provider == "tiktok":
        label = "TikTok Ads"
    elif provider == "google":
        label = "Google"
    else:
        label = "Meta"
    return (
        f"{label} 로그인 세션(OAuth state)이 만료되었거나 이미 사용되었습니다.\n\n"
        "동의·권한 화면에서 오래 머물렀거나, 완료 후 뒤로가기/새로고침을 한 경우 "
        "자주 발생합니다.\n\n"
        "해결 방법\n"
        f"1. 이 화면에서 ‘{label} 로그인 추가’를 다시 누르세요.\n"
        "2. 동의·계정 허용은 바로 진행하세요.\n"
        "3. 시크릿 창·다른 기기에서 시작했다면, 같은 브라우저에서 다시 시도하세요.\n"
        "4. 연동을 시작한 주소와 돌아오는 주소가 같은지 확인하세요 "
        "(로컬↔배포 주소를 섞으면 실패합니다)."
    )


@app.get("/connections", response_class=HTMLResponse)
def connections_page(
    request: Request,
    flash: str | None = None,
    level: str | None = None,
    onboarding: int | None = None,
    retry: str | None = None,
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    uid = int(user["id"])
    try:
        refresh_meta_available_accounts(uid)
    except Exception:  # noqa: BLE001
        pass
    try:
        probe_meta_connections(uid)
    except Exception:  # noqa: BLE001
        pass
    try:
        probe_google_connections(uid, platform="google_ads")
        probe_google_connections(uid, platform="google_search_console")
        probe_google_connections(uid, platform="google_analytics")
    except Exception:  # noqa: BLE001
        pass
    status = connection_status_summary(uid)
    # GA4: attach last-7d sessions/users for connected properties (best-effort)
    try:
        from app.collectors.ga4 import fetch_last_7d_summary

        for card in status.get("google_analytics", {}).get("connections") or []:
            if card.get("status") != "connected" or not card.get("selected_properties"):
                continue
            conn = get_connection(uid, PLATFORM_GA4, connection_id=card.get("id"))
            if not conn or not conn.get("refresh_token"):
                continue
            metrics = {}
            for pid in (card.get("selected_properties") or [])[:3]:
                try:
                    metrics[str(pid)] = fetch_last_7d_summary(
                        str(conn["refresh_token"]), str(pid)
                    )
                except Exception as exc:  # noqa: BLE001
                    metrics[str(pid)] = {"error": str(exc)[:120]}
            card["metrics_7d"] = metrics
    except Exception:  # noqa: BLE001
        pass
    integrations = integration_overview(uid)
    board = onboarding_state(uid)
    flash_title = None
    flash_action = None
    if flash and ("OAuth state" in flash or "OAuth 로그인 세션" in flash or "로그인 세션(OAuth state)" in flash):
        flash_title = "연동 세션 만료"
        if retry in (
            "/oauth/google/start",
            "/oauth/google/bundle/start",
            "/oauth/meta/start",
            "/oauth/gsc/start",
            "/oauth/ga4/start",
            "/oauth/x/start",
            "/oauth/tiktok/start",
        ):
            flash_action = {
                "label": "다시 연결하기",
                "href": retry,
            }
        elif "Analytics" in flash or "GA4" in flash:
            flash_action = {"label": "GA4 다시 연결", "href": "/oauth/ga4/start"}
        elif "Search Console" in flash:
            flash_action = {"label": "Search Console 다시 연결", "href": "/oauth/gsc/start"}
        elif "TikTok" in flash:
            flash_action = {"label": "TikTok 다시 연결", "href": "/oauth/tiktok/start"}
        elif "X Ads" in flash or flash.startswith("X "):
            flash_action = {"label": "X Ads 다시 연결", "href": "/oauth/x/start"}
        elif "Google" in flash:
            flash_action = {
                "label": "Google 다시 연결",
                "href": "/oauth/google/bundle/start",
            }
        elif "Meta" in flash:
            flash_action = {"label": "Meta 다시 연결", "href": "/oauth/meta/start"}
    return templates.TemplateResponse(
        request,
        "connections.html",
        {
            "app_name": get_settings().app_name,
            "user": user,
            "status": status,
            "flash": flash,
            "flash_level": level or "ok",
            "flash_title": flash_title,
            "flash_action": flash_action,
            "onboarding": bool(onboarding) or board.get("show"),
            "onboard_steps": board.get("steps") or [],
            "onboard_current": 2,
            "team": team_overview(user_id=uid),
            "demo_mode": get_settings().demo_mode,
            "llm_ready": get_settings().llm_configured,
            "email_ready": get_settings().email_configured,
            "google_ready": bool(status["google_ads"]["connected"] or status["google_ads"].get("env_fallback")),
            "meta_ready": bool(status["meta"]["connected"] or status["meta"].get("env_fallback")),
            "integrations": integrations,
            "meta_status": integrations["meta"],
            "connections": status,
        },
    )


@app.post("/api/onboarding/dismiss")
def api_onboarding_dismiss(user: dict = Depends(_require_user)) -> dict:
    dismiss_onboarding(int(user["id"]))
    return {"ok": True}


@app.post("/connections/meta/disconnect")
async def disconnect_meta(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    cid = form.get("connection_id")
    connection_id = int(cid) if cid else None
    delete_connection(int(user["id"]), "meta", connection_id=connection_id)
    return RedirectResponse(
        "/connections?flash=Meta%20로그인을%20해제했습니다.&level=ok",
        status_code=303,
    )


@app.post("/connections/google/disconnect")
async def disconnect_google(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    cid = form.get("connection_id")
    connection_id = int(cid) if cid else None
    delete_connection(int(user["id"]), "google_ads", connection_id=connection_id)
    return RedirectResponse(
        "/connections?flash=Google%20로그인을%20해제했습니다.&level=ok",
        status_code=303,
    )


@app.get("/oauth/meta/start")
def oauth_meta_start(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    settings = get_settings()
    if not settings.meta_app_credentials_ready:
        return RedirectResponse(
            "/connections?flash=META_APP_ID/SECRET%20필요&level=danger",
            status_code=303,
        )
    base_url = _request_oauth_base_url(request)
    state = save_oauth_state(
        int(user["id"]), "meta", {"mode": "add", "base_url": base_url}
    )
    try:
        url = meta_authorize_url(state, settings, base_url=base_url)
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    return RedirectResponse(url, status_code=302)


@app.get("/oauth/meta/callback")
def oauth_meta_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    if error:
        return RedirectResponse(
            "/connections?flash=Meta%20동의%20취소&level=warn",
            status_code=303,
        )
    if not code or not state:
        return RedirectResponse(
            "/connections?flash=Meta%20콜백%20파라미터%20없음&level=danger",
            status_code=303,
        )
    consumed = consume_oauth_state(state, "meta")
    if not consumed:
        # 브라우저/구글이 콜백을 두 번 치면 state는 이미 소비됨 → 방금 저장된 연결이면 성공 처리
        user = current_user(request)
        uid = int(user["id"]) if user else None
        if recent_platform_connection("meta", user_id=uid):
            return RedirectResponse(
                "/connections?flash="
                + quote("Meta 로그인이 이미 반영되었습니다. 광고계정을 확인하세요.")
                + "&level=ok",
                status_code=303,
            )
        return RedirectResponse(
            "/connections?flash="
            + quote(_oauth_state_expired_flash("meta"))
            + "&level=danger&retry="
            + quote("/oauth/meta/start"),
            status_code=303,
        )
    user_id, oauth_payload = consumed
    try:
        payload = exchange_meta_code(
            code, base_url=oauth_payload.get("base_url") or _request_oauth_base_url(request)
        )
        conn = save_meta_connection(user_id, payload)
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?flash={quote('Meta 연동 실패: ' + str(exc)[:100])}&level=danger",
            status_code=303,
        )
    if (conn or {}).get("status") == "pending_select":
        return RedirectResponse(
            "/connections?flash="
            + quote("Meta 로그인 추가됨. 광고계정을 선택하세요.")
            + "&level=ok",
            status_code=303,
        )
    return RedirectResponse(
        "/connections?flash=" + quote("Meta 연결 완료") + "&level=ok",
        status_code=303,
    )


@app.post("/oauth/meta/select")
async def oauth_meta_select(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    selected = [str(v) for v in form.getlist("account_ids") if str(v).strip()]
    cid_raw = form.get("connection_id")
    connection_id = int(cid_raw) if cid_raw else None
    conn = get_connection(int(user["id"]), "meta", connection_id=connection_id)
    if not conn or not conn.get("access_token"):
        return RedirectResponse(
            "/connections?flash=" + quote("먼저 Meta 연결을 하세요") + "&level=danger",
            status_code=303,
        )
    try:
        extra = conn.get("meta") or {}
        save_meta_connection(
            int(user["id"]),
            {
                "access_token": conn.get("access_token"),
                "expires_at": conn.get("expires_at"),
                "available_accounts": extra.get("available_accounts") or [],
                "connection_key": conn.get("connection_key"),
                "label": conn.get("label"),
            },
            selected_account_ids=selected,
            status="connected",
            connection_key=str(conn.get("connection_key") or "default"),
            label=str(conn.get("label") or ""),
        )
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    return RedirectResponse(
        "/connections?flash=" + quote("Meta 광고계정 선택 완료") + "&level=ok",
        status_code=303,
    )


@app.get("/oauth/google/start")
def oauth_google_start(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    settings = get_settings()
    if not (settings.google_ads_client_id and settings.google_ads_client_secret):
        return RedirectResponse(
            "/connections?tab=google&flash=GOOGLE_ADS_CLIENT_ID/SECRET%20필요&level=danger",
            status_code=303,
        )
    base_url = _request_oauth_base_url(request)
    state = save_oauth_state(
        int(user["id"]), "google_ads", {"mode": "add", "base_url": base_url}
    )
    try:
        url = google_authorize_url(state, settings, base_url=base_url)
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?tab=google&flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    return RedirectResponse(url, status_code=302)


@app.get("/oauth/google/bundle/start")
def oauth_google_bundle_start(request: Request):
    """One Google consent covering Ads + Search Console + GA4."""
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    settings = get_settings()
    if not (settings.google_ads_client_id and settings.google_ads_client_secret):
        return RedirectResponse(
            "/connections?tab=google&flash=GOOGLE_ADS_CLIENT_ID/SECRET%20필요&level=danger",
            status_code=303,
        )
    base_url = _request_oauth_base_url(request)
    state = save_oauth_state(
        int(user["id"]),
        "google_ads",
        {"mode": "bundle", "base_url": base_url},
    )
    try:
        url = google_bundle_authorize_url(state, settings, base_url=base_url)
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?tab=google&flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    return RedirectResponse(url, status_code=302)


@app.get("/oauth/google/callback")
def oauth_google_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    if error:
        return RedirectResponse(
            "/connections?tab=google&flash=Google%20동의%20취소&level=warn",
            status_code=303,
        )
    if not code or not state:
        return RedirectResponse(
            "/connections?tab=google&flash=Google%20콜백%20파라미터%20없음&level=danger",
            status_code=303,
        )
    consumed = consume_oauth_state(state, "google_ads")
    if not consumed:
        # 첫 콜백은 성공했는데 같은 URL이 한 번 더 열리면 state 만료로 보임
        user = current_user(request)
        uid = int(user["id"]) if user else None
        if recent_platform_connection("google_ads", user_id=uid):
            return RedirectResponse(
                "/connections?tab=google&flash="
                + quote("Google 로그인이 이미 반영되었습니다. 계정을 확인하세요.")
                + "&level=ok",
                status_code=303,
            )
        return RedirectResponse(
            "/connections?tab=google&flash="
            + quote(_oauth_state_expired_flash("google"))
            + "&level=danger&retry="
            + quote("/oauth/google/bundle/start"),
            status_code=303,
        )
    user_id, oauth_payload = consumed
    bundle = str(oauth_payload.get("mode") or "") == "bundle"
    base = oauth_payload.get("base_url") or _request_oauth_base_url(request)
    try:
        if bundle:
            payload = exchange_google_bundle_code(code, base_url=base)
            saved = save_google_bundle_connections(user_id, payload)
            gsc_conn = saved.get("google_search_console") or {}
            if (gsc_conn.get("status") == "connected") and gsc_conn.get(
                "account_ids_list"
            ):
                upsert_sites_from_selection(
                    user_id,
                    int(gsc_conn["id"]),
                    list(gsc_conn.get("account_ids_list") or []),
                )
            pending = []
            for key, label in (
                ("google_ads", "Ads"),
                ("google_search_console", "Search Console"),
                ("google_analytics", "GA4"),
            ):
                row = saved.get(key) or {}
                if row.get("status") == "pending_select":
                    pending.append(label)
            msg = "Google 한 번에 연결됨"
            if pending:
                msg += ". " + "·".join(pending) + " 항목을 선택하세요."
            elif payload.get("warnings"):
                msg += ". 일부 목록은 나중에 다시 불러올 수 있습니다."
            else:
                msg += "."
            return RedirectResponse(
                "/connections?tab=google&flash=" + quote(msg) + "&level=ok",
                status_code=303,
            )
        payload = exchange_google_code(code, base_url=base)
        save_google_connection(user_id, payload)
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            "/connections?tab=google&flash="
            + quote("Google 연동 실패: " + str(exc)[:100])
            + "&level=danger",
            status_code=303,
        )
    return RedirectResponse(
        "/connections?tab=google&flash="
        + quote("Google 로그인 추가됨. Ads 고객을 선택하세요.")
        + "&level=ok",
        status_code=303,
    )


@app.post("/oauth/google/select")
async def oauth_google_select(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    selected = [str(v) for v in form.getlist("customer_ids") if str(v).strip()]
    if not selected and form.get("customer_id"):
        selected = [str(form.get("customer_id"))]
    login_customer_id = str(form.get("login_customer_id") or "").strip()
    cid_raw = form.get("connection_id")
    connection_id = int(cid_raw) if cid_raw else None
    conn = get_connection(int(user["id"]), "google_ads", connection_id=connection_id)
    if not conn or not conn.get("refresh_token"):
        return RedirectResponse(
            "/connections?flash=" + quote("먼저 Google 연결을 하세요") + "&level=danger",
            status_code=303,
        )
    try:
        extra = conn.get("meta") or {}
        available = extra.get("available_customers") or list(
            conn.get("account_ids_list") or []
        )
        save_google_connection(
            int(user["id"]),
            {
                "refresh_token": conn["refresh_token"],
                "access_token": conn.get("access_token"),
                "available_customers": available,
                "connection_key": conn.get("connection_key"),
                "label": conn.get("label"),
            },
            selected_customer_ids=selected,
            login_customer_id=login_customer_id,
            status="connected",
            connection_key=str(conn.get("connection_key") or "default"),
            label=str(conn.get("label") or ""),
        )
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    return RedirectResponse(
        "/connections?tab=google&flash="
        + quote("Google Ads 계정 선택 완료")
        + "&level=ok",
        status_code=303,
    )


@app.post("/connections/gsc/disconnect")
async def disconnect_gsc(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    cid = form.get("connection_id")
    connection_id = int(cid) if cid else None
    delete_connection(int(user["id"]), PLATFORM_GSC, connection_id=connection_id)
    return RedirectResponse(
        "/connections?flash="
        + quote("Search Console 로그인을 해제했습니다.")
        + "&level=ok",
        status_code=303,
    )


@app.get("/oauth/gsc/start")
def oauth_gsc_start(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    settings = get_settings()
    if not (settings.google_ads_client_id and settings.google_ads_client_secret):
        return RedirectResponse(
            "/connections?flash=GOOGLE_ADS_CLIENT_ID/SECRET%20필요&level=danger",
            status_code=303,
        )
    base_url = _request_oauth_base_url(request)
    state = save_oauth_state(
        int(user["id"]), PLATFORM_GSC, {"mode": "add", "base_url": base_url}
    )
    try:
        url = gsc_authorize_url(state, settings, base_url=base_url)
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    return RedirectResponse(url, status_code=302)


@app.get("/oauth/gsc/callback")
def oauth_gsc_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    if error:
        return RedirectResponse(
            "/connections?flash=" + quote("Search Console 동의 취소") + "&level=warn",
            status_code=303,
        )
    if not code or not state:
        return RedirectResponse(
            "/connections?flash="
            + quote("Search Console 콜백 파라미터 없음")
            + "&level=danger",
            status_code=303,
        )
    consumed = consume_oauth_state(state, PLATFORM_GSC)
    if not consumed:
        user = current_user(request)
        uid = int(user["id"]) if user else None
        if recent_platform_connection(PLATFORM_GSC, user_id=uid):
            return RedirectResponse(
                "/connections?flash="
                + quote("Search Console 로그인이 이미 반영되었습니다. 사이트를 확인하세요.")
                + "&level=ok",
                status_code=303,
            )
        return RedirectResponse(
            "/connections?flash="
            + quote(_oauth_state_expired_flash("gsc"))
            + "&level=danger&retry="
            + quote("/oauth/gsc/start"),
            status_code=303,
        )
    user_id, oauth_payload = consumed
    try:
        payload = exchange_gsc_code(
            code,
            base_url=oauth_payload.get("base_url") or _request_oauth_base_url(request),
        )
        conn = save_gsc_connection(user_id, payload)
        if (conn or {}).get("status") == "connected" and (conn or {}).get(
            "account_ids_list"
        ):
            upsert_sites_from_selection(
                user_id,
                int(conn["id"]),
                list(conn.get("account_ids_list") or []),
            )
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?flash={quote('Search Console 연동 실패: ' + str(exc)[:100])}&level=danger",
            status_code=303,
        )
    if (conn or {}).get("status") == "pending_select":
        return RedirectResponse(
            "/connections?flash="
            + quote("Search Console 로그인 추가됨. 사이트를 선택하세요.")
            + "&level=ok",
            status_code=303,
        )
    return RedirectResponse(
        "/connections?tab=google&flash="
        + quote("Search Console 연결 완료")
        + "&level=ok",
        status_code=303,
    )


@app.post("/oauth/gsc/select")
async def oauth_gsc_select(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    selected = [str(v) for v in form.getlist("site_urls") if str(v).strip()]
    cid_raw = form.get("connection_id")
    connection_id = int(cid_raw) if cid_raw else None
    conn = get_connection(int(user["id"]), PLATFORM_GSC, connection_id=connection_id)
    if not conn or not conn.get("refresh_token"):
        return RedirectResponse(
            "/connections?flash="
            + quote("먼저 Search Console 연결을 하세요")
            + "&level=danger",
            status_code=303,
        )
    try:
        upsert_sites_from_selection(int(user["id"]), int(conn["id"]), selected)
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    return RedirectResponse(
        "/connections?tab=google&flash="
        + quote("Search Console 사이트 선택 완료")
        + "&level=ok",
        status_code=303,
    )


@app.post("/connections/ga4/disconnect")
async def disconnect_ga4(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    cid = form.get("connection_id")
    connection_id = int(cid) if cid else None
    delete_connection(int(user["id"]), PLATFORM_GA4, connection_id=connection_id)
    return RedirectResponse(
        "/connections?flash="
        + quote("GA4 로그인을 해제했습니다.")
        + "&level=ok",
        status_code=303,
    )


@app.get("/oauth/ga4/start")
def oauth_ga4_start(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    settings = get_settings()
    if not (settings.google_ads_client_id and settings.google_ads_client_secret):
        return RedirectResponse(
            "/connections?flash=GOOGLE_ADS_CLIENT_ID/SECRET%20필요&level=danger",
            status_code=303,
        )
    base_url = _request_oauth_base_url(request)
    state = save_oauth_state(
        int(user["id"]), PLATFORM_GA4, {"mode": "add", "base_url": base_url}
    )
    try:
        url = ga4_authorize_url(state, settings, base_url=base_url)
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    return RedirectResponse(url, status_code=302)


@app.get("/oauth/ga4/callback")
def oauth_ga4_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    if error:
        return RedirectResponse(
            "/connections?flash=" + quote("GA4 동의 취소") + "&level=warn",
            status_code=303,
        )
    if not code or not state:
        return RedirectResponse(
            "/connections?flash="
            + quote("GA4 콜백 파라미터 없음")
            + "&level=danger",
            status_code=303,
        )
    consumed = consume_oauth_state(state, PLATFORM_GA4)
    if not consumed:
        user = current_user(request)
        uid = int(user["id"]) if user else None
        if recent_platform_connection(PLATFORM_GA4, user_id=uid):
            return RedirectResponse(
                "/connections?flash="
                + quote("GA4 로그인이 이미 반영되었습니다. 속성을 확인하세요.")
                + "&level=ok",
                status_code=303,
            )
        return RedirectResponse(
            "/connections?flash="
            + quote(_oauth_state_expired_flash("ga4"))
            + "&level=danger&retry="
            + quote("/oauth/ga4/start"),
            status_code=303,
        )
    user_id, oauth_payload = consumed
    try:
        payload = exchange_ga4_code(
            code,
            base_url=oauth_payload.get("base_url") or _request_oauth_base_url(request),
        )
        conn = save_ga4_connection(user_id, payload)
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?flash={quote('GA4 연동 실패: ' + str(exc)[:100])}&level=danger",
            status_code=303,
        )
    if (conn or {}).get("status") == "pending_select":
        return RedirectResponse(
            "/connections?flash="
            + quote("GA4 로그인 추가됨. 속성을 선택하세요.")
            + "&level=ok",
            status_code=303,
        )
    return RedirectResponse(
        "/connections?tab=google&flash="
        + quote("GA4 연결 완료")
        + "&level=ok",
        status_code=303,
    )


@app.post("/oauth/ga4/select")
async def oauth_ga4_select(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    selected = [str(v) for v in form.getlist("property_ids") if str(v).strip()]
    cid_raw = form.get("connection_id")
    connection_id = int(cid_raw) if cid_raw else None
    conn = get_connection(int(user["id"]), PLATFORM_GA4, connection_id=connection_id)
    if not conn or not conn.get("refresh_token"):
        return RedirectResponse(
            "/connections?flash="
            + quote("먼저 GA4 연결을 하세요")
            + "&level=danger",
            status_code=303,
        )
    try:
        save_ga4_connection(
            int(user["id"]),
            {
                "refresh_token": conn.get("refresh_token"),
                "access_token": conn.get("access_token"),
                "available_properties": (conn.get("meta") or {}).get(
                    "available_properties"
                )
                or [],
                "connection_key": conn.get("connection_key"),
                "label": conn.get("label"),
            },
            selected_property_ids=selected,
            connection_key=conn.get("connection_key"),
            label=conn.get("label"),
        )
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    return RedirectResponse(
        "/connections?tab=google&flash="
        + quote("GA4 속성 선택 완료")
        + "&level=ok",
        status_code=303,
    )


@app.post("/connections/x/disconnect")
async def disconnect_x(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    cid = form.get("connection_id")
    connection_id = int(cid) if cid else None
    delete_connection(int(user["id"]), PLATFORM_X, connection_id=connection_id)
    return RedirectResponse(
        "/connections?flash="
        + quote("X Ads 로그인을 해제했습니다.")
        + "&level=ok",
        status_code=303,
    )


@app.get("/oauth/x/start")
def oauth_x_start(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    settings = get_settings()
    if not settings.x_oauth_ready:
        return RedirectResponse(
            "/connections?flash=X_CLIENT_ID/SECRET%20필요&level=danger",
            status_code=303,
        )
    base_url = _request_oauth_base_url(request)
    code_verifier, code_challenge = make_pkce_pair()
    state = save_oauth_state(
        int(user["id"]),
        PLATFORM_X,
        {
            "mode": "add",
            "base_url": base_url,
            "code_verifier": code_verifier,
        },
    )
    try:
        url = x_authorize_url(
            state, code_challenge, settings, base_url=base_url
        )
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    return RedirectResponse(url, status_code=302)


@app.get("/oauth/x/callback")
def oauth_x_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    if error:
        return RedirectResponse(
            "/connections?flash=" + quote("X Ads 동의 취소") + "&level=warn",
            status_code=303,
        )
    if not code or not state:
        return RedirectResponse(
            "/connections?flash="
            + quote("X Ads 콜백 파라미터 없음")
            + "&level=danger",
            status_code=303,
        )
    consumed = consume_oauth_state(state, PLATFORM_X)
    if not consumed:
        user = current_user(request)
        uid = int(user["id"]) if user else None
        if recent_platform_connection(PLATFORM_X, user_id=uid):
            return RedirectResponse(
                "/connections?flash="
                + quote("X Ads 로그인이 이미 반영되었습니다. 계정을 확인하세요.")
                + "&level=ok",
                status_code=303,
            )
        return RedirectResponse(
            "/connections?flash="
            + quote(_oauth_state_expired_flash("x"))
            + "&level=danger&retry="
            + quote("/oauth/x/start"),
            status_code=303,
        )
    user_id, oauth_payload = consumed
    code_verifier = str(oauth_payload.get("code_verifier") or "")
    if not code_verifier:
        return RedirectResponse(
            "/connections?flash="
            + quote("X PKCE verifier가 없습니다. 다시 연결하세요.")
            + "&level=danger&retry="
            + quote("/oauth/x/start"),
            status_code=303,
        )
    try:
        payload = exchange_x_code(
            code,
            code_verifier,
            base_url=oauth_payload.get("base_url") or _request_oauth_base_url(request),
        )
        conn = save_x_connection(user_id, payload)
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?flash={quote('X Ads 연동 실패: ' + str(exc)[:100])}&level=danger",
            status_code=303,
        )
    if (conn or {}).get("status") == "pending_select":
        return RedirectResponse(
            "/connections?flash="
            + quote("X Ads 로그인 추가됨. 광고계정을 선택하세요.")
            + "&level=ok",
            status_code=303,
        )
    return RedirectResponse(
        "/connections?flash="
        + quote("X Ads 연결 완료")
        + "&level=ok",
        status_code=303,
    )


@app.post("/oauth/x/select")
async def oauth_x_select(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    selected = [str(v) for v in form.getlist("account_ids") if str(v).strip()]
    cid_raw = form.get("connection_id")
    connection_id = int(cid_raw) if cid_raw else None
    conn = get_connection(int(user["id"]), PLATFORM_X, connection_id=connection_id)
    if not conn or not (conn.get("refresh_token") or conn.get("access_token")):
        return RedirectResponse(
            "/connections?flash="
            + quote("먼저 X Ads 연결을 하세요")
            + "&level=danger",
            status_code=303,
        )
    try:
        save_x_connection(
            int(user["id"]),
            {
                "refresh_token": conn.get("refresh_token"),
                "access_token": conn.get("access_token"),
                "expires_at": conn.get("expires_at"),
                "available_accounts": (conn.get("meta") or {}).get(
                    "available_accounts"
                )
                or [],
                "connection_key": conn.get("connection_key"),
                "label": conn.get("label"),
                "identity": (conn.get("meta") or {}).get("identity") or {},
            },
            selected_account_ids=selected,
            connection_key=conn.get("connection_key"),
            label=conn.get("label"),
        )
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    return RedirectResponse(
        "/connections?flash="
        + quote("X Ads 계정 선택 완료")
        + "&level=ok",
        status_code=303,
    )


@app.post("/connections/tiktok/disconnect")
async def disconnect_tiktok(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    cid = form.get("connection_id")
    connection_id = int(cid) if cid else None
    delete_connection(int(user["id"]), PLATFORM_TIKTOK, connection_id=connection_id)
    return RedirectResponse(
        "/connections?flash="
        + quote("TikTok Ads 로그인을 해제했습니다.")
        + "&level=ok",
        status_code=303,
    )


@app.get("/oauth/tiktok/start")
def oauth_tiktok_start(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    settings = get_settings()
    if not settings.tiktok_oauth_ready:
        return RedirectResponse(
            "/connections?flash=TIKTOK_APP_ID/SECRET%20필요&level=danger",
            status_code=303,
        )
    base_url = _request_oauth_base_url(request)
    state = save_oauth_state(
        int(user["id"]),
        PLATFORM_TIKTOK,
        {"mode": "add", "base_url": base_url},
    )
    try:
        url = tiktok_authorize_url(state, settings, base_url=base_url)
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    return RedirectResponse(url, status_code=302)


@app.get("/oauth/tiktok/callback")
def oauth_tiktok_callback(
    request: Request,
    auth_code: str | None = None,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    if error:
        return RedirectResponse(
            "/connections?flash=" + quote("TikTok Ads 동의 취소") + "&level=warn",
            status_code=303,
        )
    token_code = (auth_code or code or "").strip()
    if not token_code or not state:
        return RedirectResponse(
            "/connections?flash="
            + quote("TikTok Ads 콜백 파라미터 없음")
            + "&level=danger",
            status_code=303,
        )
    consumed = consume_oauth_state(state, PLATFORM_TIKTOK)
    if not consumed:
        user = current_user(request)
        uid = int(user["id"]) if user else None
        if recent_platform_connection(PLATFORM_TIKTOK, user_id=uid):
            return RedirectResponse(
                "/connections?flash="
                + quote("TikTok Ads 로그인이 이미 반영되었습니다. 계정을 확인하세요.")
                + "&level=ok",
                status_code=303,
            )
        return RedirectResponse(
            "/connections?flash="
            + quote(_oauth_state_expired_flash("tiktok"))
            + "&level=danger&retry="
            + quote("/oauth/tiktok/start"),
            status_code=303,
        )
    user_id, _oauth_payload = consumed
    try:
        payload = exchange_tiktok_code(token_code)
        conn = save_tiktok_connection(user_id, payload)
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?flash={quote('TikTok Ads 연동 실패: ' + str(exc)[:100])}&level=danger",
            status_code=303,
        )
    if (conn or {}).get("status") == "pending_select":
        return RedirectResponse(
            "/connections?flash="
            + quote("TikTok Ads 로그인 추가됨. 광고주를 선택하세요.")
            + "&level=ok",
            status_code=303,
        )
    return RedirectResponse(
        "/connections?flash="
        + quote("TikTok Ads 연결 완료")
        + "&level=ok",
        status_code=303,
    )


@app.post("/oauth/tiktok/select")
async def oauth_tiktok_select(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    selected = [str(v) for v in form.getlist("account_ids") if str(v).strip()]
    cid_raw = form.get("connection_id")
    connection_id = int(cid_raw) if cid_raw else None
    conn = get_connection(
        int(user["id"]), PLATFORM_TIKTOK, connection_id=connection_id
    )
    if not conn or not conn.get("access_token"):
        return RedirectResponse(
            "/connections?flash="
            + quote("먼저 TikTok Ads 연결을 하세요")
            + "&level=danger",
            status_code=303,
        )
    try:
        save_tiktok_connection(
            int(user["id"]),
            {
                "access_token": conn.get("access_token"),
                "available_accounts": (conn.get("meta") or {}).get(
                    "available_accounts"
                )
                or [],
                "connection_key": conn.get("connection_key"),
                "label": conn.get("label"),
                "scope": (conn.get("meta") or {}).get("scope") or [],
            },
            selected_account_ids=selected,
            connection_key=conn.get("connection_key"),
            label=conn.get("label"),
        )
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/connections?flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    return RedirectResponse(
        "/connections?flash="
        + quote("TikTok Ads 계정 선택 완료")
        + "&level=ok",
        status_code=303,
    )


@app.get("/seo", response_class=HTMLResponse)
def seo_page(
    request: Request,
    site_id: int | None = None,
    date: str | None = None,
    flash: str | None = None,
    level: str | None = None,
):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    uid = int(user["id"])
    ctx = seo_page_context(uid, site_id=site_id, metric_date=date)
    status = connection_status_summary(uid)
    integrations = integration_overview(uid)
    return templates.TemplateResponse(
        request,
        "seo.html",
        {
            "app_name": get_settings().app_name,
            "user": user,
            "team": team_overview(user_id=uid),
            "flash": flash,
            "flash_level": level or "ok",
            "llm_ready": get_settings().llm_configured,
            "email_ready": get_settings().email_configured,
            "google_ready": bool(status["google_ads"]["connected"] or status["google_ads"].get("env_fallback")),
            "meta_ready": bool(status["meta"]["connected"] or status["meta"].get("env_fallback")),
            "integrations": integrations,
            "meta_status": integrations["meta"],
            "connections": status,
            **ctx,
        },
    )


@app.post("/seo/keywords/add")
async def seo_keywords_add(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    site_id = int(form.get("site_id") or 0)
    keyword = str(form.get("keyword") or "")
    target_url = str(form.get("target_url") or "")
    try:
        add_keyword(site_id, keyword, user_id=int(user["id"]), target_url=target_url)
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/seo?site_id={site_id}&flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    return RedirectResponse(
        f"/seo?site_id={site_id}&flash={quote('추적 키워드를 추가했습니다.')}&level=ok",
        status_code=303,
    )


@app.post("/seo/keywords/deactivate")
async def seo_keywords_deactivate(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    site_id = int(form.get("site_id") or 0)
    keyword_id = int(form.get("keyword_id") or 0)
    deactivate_keyword(keyword_id, user_id=int(user["id"]))
    return RedirectResponse(
        f"/seo?site_id={site_id}&flash={quote('추적을 중지했습니다.')}&level=ok",
        status_code=303,
    )


@app.post("/seo/discover/add")
async def seo_discover_add(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    site_id = int(form.get("site_id") or 0)
    keyword = str(form.get("keyword") or "")
    try:
        add_keyword(site_id, keyword, user_id=int(user["id"]))
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/seo?site_id={site_id}&flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    return RedirectResponse(
        f"/seo?site_id={site_id}&flash={quote('발굴 키워드를 추적에 추가했습니다.')}&level=ok",
        status_code=303,
    )


@app.post("/seo/actions/create")
async def seo_actions_create(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    site_id = int(form.get("site_id") or 0)
    keyword_id_raw = form.get("keyword_id")
    keyword_id = int(keyword_id_raw) if keyword_id_raw else None
    metric_date = str(form.get("metric_date") or "") or None
    title = str(form.get("title") or "").strip()
    notes = str(form.get("notes") or "")
    if not title:
        kw = str(form.get("keyword") or "").strip()
        title = f"{kw} 노출 개선" if kw else "검색 노출 조치"
    try:
        create_seo_action(
            user_id=int(user["id"]),
            site_id=site_id,
            title=title,
            keyword_id=keyword_id,
            metric_date=metric_date,
            notes=notes,
            create_task=True,
        )
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/seo?site_id={site_id}&flash={quote(str(exc)[:120])}&level=danger",
            status_code=303,
        )
    q = f"/seo?site_id={site_id}"
    if metric_date:
        q += f"&date={quote(metric_date)}"
    return RedirectResponse(
        q + f"&flash={quote('조치 할 일을 만들었습니다.')}&level=ok",
        status_code=303,
    )


@app.post("/seo/sync")
async def seo_sync_now(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    site_id = int(form.get("site_id") or 0)
    metric_date = str(form.get("metric_date") or "") or None
    try:
        result = sync_site(site_id, user_id=int(user["id"]), metric_date=metric_date)
        day = result.get("metric_date") or ""
        return RedirectResponse(
            f"/seo?site_id={site_id}&date={quote(day)}"
            f"&flash={quote('Search Console 데이터를 동기화했습니다.')}&level=ok",
            status_code=303,
        )
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            f"/seo?site_id={site_id}&flash={quote(str(exc)[:160])}&level=danger",
            status_code=303,
        )

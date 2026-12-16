# Phase 4 — Meta App Live / App Review

목표: **다른 광고주 계정**도 Meta로 연결해 Insights를 읽을 수 있게  
`ads_read`(필수) · `business_management`(현재 코드 요청) **Advanced Access** + 앱 **Live**.

코드 연동·콜백·장기 토큰 교환은 이미 동작합니다.  
남은 일은 **Meta 개발자 콘솔 검수·사업자 인증**입니다.

---

## 현재 서버 상태 (2026-12-16)

- [x] `APP_BASE_URL=https://adpulse.coreset.im`
- [x] Redirect: `https://adpulse.coreset.im/oauth/meta/callback`
- [x] OAuth scope(코드): `ads_read,business_management`
- [x] 연결 후 자동 장기 토큰 교환 (~60일)
- [x] 재연결 UX: `/connections?tab=meta`
- [x] 스모크: user 연결·계정 선택·Insights 호출 OK (집행 없으면 0행 정상)

공개 URL

| 용도 | URL |
|------|-----|
| 홈 | https://adpulse.coreset.im |
| 개인정보 | https://adpulse.coreset.im/privacy |
| 약관 | https://adpulse.coreset.im/terms |
| 지원 | https://adpulse.coreset.im/support |
| 연동 | https://adpulse.coreset.im/connections |

팩 출력: `python scripts/print_meta_review_pack.py`

---

## 콘솔에서 할 일 (순서)

### 1) 앱·로그인 설정

1. [Meta for Developers](https://developers.facebook.com/apps/) → AdPulse 앱
2. **앱 설정 → 기본 설정**
   - 앱 도메인: `adpulse.coreset.im`
   - 개인정보처리방침 URL: `https://adpulse.coreset.im/privacy`
   - 이용약관 URL: `https://adpulse.coreset.im/terms`
   - 앱 아이콘·카테고리 채워 두기
3. **Facebook 로그인 → 설정**
   - Client OAuth Login / Web OAuth Login **ON**
   - Valid OAuth Redirect URIs:
     `https://adpulse.coreset.im/oauth/meta/callback`
4. 제품: **Marketing API** 추가돼 있는지 확인

### 2) 사업자·액세스 검증

Advanced Access는 보통 아래가 필요합니다.

- [ ] **Business Verification** (사업자 인증)
- [ ] 다른 비즈니스를 위한 앱이면 **Access Verification** (Tech Provider 계열)
- [ ] 앱이 Business Manager에 연결돼 있는지

### 3) Permissions and Features → Advanced 요청

**App Review → Permissions and Features**

| 권한 | 우선순위 | 비고 |
|------|----------|------|
| `ads_read` | **필수** | 타사 광고계정 Insights (spend/clicks/conversions 등) |
| `business_management` | 유지(코드) | 계정/자산 나열 보조. Meta 문서상 페이지 권한 의존이 있어 반려 시 `ads_read`만으로도 `me/adaccounts`는 동작하는 경우가 많음 |

요청 시 **상세 사용 목적 + 스크린캐스트** 필수.

### 4) 앱 모드 Live

검수 승인 후 (또는 Development에서 Live 전환 가능 시점에)

- 앱 모드: **Live**
- 일반 Facebook 사용자도 `/oauth/meta/start`로 로그인 가능해야 함

---

## 제출용 문구 (복붙)

### ads_read — Use case (English)

```text
AdPulse is a dashboard for small advertisers and agencies.
After Facebook Login, the user selects one or more ad accounts they can access.
We call the Ads Insights API (ads_read) to show campaign spend, clicks, impressions,
conversions/installs, and “currently running ads” on https://adpulse.coreset.im .
We only read performance data the user explicitly granted; we do not create or edit ads.
```

### ads_read — 한글 요약 (내부용)

```text
AdPulse는 소규모 광고주·대행사용 대시보드입니다.
Meta 로그인 후 사용자가 선택한 광고계정의 Insights만 읽어
집행비·클릭·노출·전환/설치·집행 중 광고를 보여 줍니다.
광고 생성·수정은 하지 않습니다.
```

### business_management — Use case (English)

```text
We request business_management so that after Facebook Login we can list ad accounts
and related business assets the user can access, then let them pick which accounts
to sync into AdPulse. We do not claim or transfer assets without user action in our UI.
Primary data displayed still comes from Ads Insights via ads_read.
```

---

## 스크린캐스트 촬영 대본 (3~5분)

심사자가 따라 할 수 있게 **소리 없이** 화면만 또렷이.

1. 브라우저에서 `https://adpulse.coreset.im/login` 로그인  
2. `/connections` → **Meta** 탭 → **Meta 로그인 추가**  
3. Facebook 동의 화면에서 `ads_read` / `business_management` 허용  
4. AdPulse로 돌아와 **광고계정 체크 → 선택 저장**  
5. 홈(`/`)에서  
   - **지금 돌아가는 광고** 또는 캠페인 성과 표에 Meta 수치 표시  
   - spend / clicks 등 숫자 보이도록 스크롤  
6. (선택) 리포트·알림 화면 한 컷

**팁:** 집행이 없는 날이면 0행일 수 있음 → 최근 집행이 있는 계정/날짜로 찍거나, 대시보드 KPI에 Meta spend가 잡힌 화면을 보여 주세요.

테스트 계정: 앱 **Roles**에 심사용 테스터를 넣고, 제출 폼에 로그인 방법·테스트 광고계정 안내를 적습니다.

---

## 반려 시 자주 나오는 이유

- 스크린캐스트에 **Insights 수치가 안 보임**
- 권한이 과다 (`ads_management` 등 불필요 권한)
- Privacy/Terms URL 404·미기입
- Redirect URI 불일치
- Business Verification 미완료
- `business_management`만 요청하고 페이지 의존 권한/설명이 없음 → 우선 `ads_read` 승인에 집중

---

## 코드/운영 메모

- OAuth: `app/services/oauth.py` (`ads_read,business_management`, 장기 토큰 교환)
- 수집: `app/collectors/meta_ads.py`
- 토큰 무효 UX: 대시보드 → `/connections?tab=meta` 재연결 (만료/세션 끊김 문구)
- 레거시 “Graph Explorer 장기 토큰 교환” 안내는 OAuth 연동과 별개

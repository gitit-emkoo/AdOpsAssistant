# AdOps Assistant 공개 출시 페이즈 (1~6)

목표: 일반 사용자가 `https://adpulse.coreset.im`에서  
**가입 → 광고 연동(경고 최소화) → 대시보드 사용**.  
결제는 보류(오픈 베타).  
구 duckdns 호스트는 301 리다이렉트만 유지(앱 호스트 아님).

브랜드: **AdPulse** · pill `AI Assistant`  
랜딩: `/` (비로그인) — 페인포인트 직격 카피 + 대시보드 목업

역할 분담

| 역할 | 담당 |
|------|------|
| 앱 구현·배포·운영 체크 | AI(구현) |
| 브랜딩(로고 파일, 동의화면 문구, 데모 영상·콘솔 제출) | 운영자(사용자) |

결정된 Phase 0

- 가입: **누구나** (`ALLOW_REGISTER=true`)
- 지원 메일: **cokwcc@gmail.com**
- 약관/개인정보: kimlawtech 초안 참고 작성
- 1차: **오픈 베타 · 무결제**
- Google OAuth 검증: Phase 2에서 진행

---

## Phase 1 — 정책·공개 URL `[완료]`

앱 측

- [x] `/privacy` 개인정보 처리방침
- [x] `/terms` 이용약관
- [x] 로그인/가입/레일에 링크
- [x] 지원 메일 노출 (`SUPPORT_EMAIL`)
- [x] 공개 가입 오픈
- [x] 가입 시 약관·개인정보 동의
- [x] 커밋·푸시·Oracle 배포 (`5ff3e91`)

공개 URL

- https://adpulse.coreset.im/privacy
- https://adpulse.coreset.im/terms
- https://adpulse.coreset.im/support

브랜딩

- [x] 서비스명 AdPulse + AI Assistant pill (앱/랜딩 반영)
- [x] 로고 이미지 파일 (동의화면·파비콘 · `pulse512`)
- [x] Google 동의화면 문구·영상 제출 (검토 중)

---

## Phase 2 — Google Cloud 공개 설정 `[검증 제출 · 검토 중]`

앱 측(구현)

- [x] 검증 제출용 팩(문서·스크립트·공개 지원 페이지) 제공
- [x] `/support` 공개
- [x] Redirect URI / scope / 정책 URL 문서화·팩 출력 스크립트
- [x] 연동 페이지에 검증 전 임시 안내
- [x] 도메인 `adpulse.coreset.im` 전환 + duckdns 레거시 정리(301)

운영자(브랜딩·콘솔)

- [x] OAuth 동의 화면: External + **In production**
- [x] 앱 이름·로고·홈·지원 메일·개인정보·약관 URL 입력
- [x] Authorized domains: `coreset.im` (duckdns 콘솔 삭제 완료)
- [x] Redirect: `https://adpulse.coreset.im/oauth/google/callback` (+ `/oauth/gsc/callback`)
- [x] Scope 등록: `adwords` + `webmasters.readonly` + openid/email/profile
- [x] **앱 검증(Verification)** 제출 + 데모 영상(검토 중)
- [x] Google Ads API 액세스 레벨: **Explorer** (오픈 베타 충분 · Basic은 트래픽 늘면)
- [x] 콘솔에서 duckdns Authorized domain / Redirect URI 삭제

상세 체크리스트: [`docs/phase2-google-oauth.md`](./phase2-google-oauth.md)

---

## Phase 3 — 앱 공개 UX/기능 `[완료]`

- [x] Google 토큰 만료 시 “연결됨”이 아니라 **재연결 필요** 명확화
- [x] 연동 페이지에 검증 전 임시 안내(“계속 진행” 가이드)
- [x] 온보딩: 가입 → 연동 → 수신자 흐름 고정
- [x] 연동 상태를 상단 신호등으로 이동 (레일 정리)
- [x] 설정/계정 아이콘 메뉴 (로그아웃·약관·계정·2FA·탈퇴)
- [x] 팀 햄버거 메뉴
- [x] Gemini식 고정 사이드바 (메뉴·메모·하단 계정/설정 + 접기)
- [x] 랜딩/소개 페이지 (`/` 비로그인 → AdPulse 랜딩)
- [x] SEO 검색 노출 (Google Search Console 연동·일일 키워드 표·발굴·조치)

---

## 지금 할 일

운영 URL: **`https://adpulse.coreset.im`**

**비즈니스 정책 (합의)**  
- 오픈 베타 **선착순 100명 무료** · **결제 연동은 100명 이후**  
- 포지션: **소규모 광고주용 Meta×Google 한눈 현황 + AI 크로스 진단·해결 제안** (+ 집행 상태)  
- 메시지: “탭 두 개면 된다” 함정 → **현황 취합이 아니라 진단·다음 액션**  
- 온보딩: 사업·매체·목표·중요 결과 파악 → 프로필별 지표·쉬운 용어 `(CTR)`  

**다음 실행 순서**  
1. UI/UX·랜딩 포지셔닝 (1차 완료 · 진단 액션카드까지)  
2. **이상감지 · 알림** — **메일 + 슬랙 Incoming Webhook** (광고 시작/종료 + 지출 급변). 카카오 알림톡은 중계사 이후.  
3. 채널 확장: **GA4 (연동 MVP) → X Ads (연동 MVP · Ads API 승인 대기) → TikTok (연동 MVP)**  
   - GA4: OAuth `analytics.readonly` · 속성 선택 · 연동 화면 7일 세션/활성사용자  
   - 콘솔에 Redirect `{APP_BASE_URL}/oauth/ga4/callback` + Analytics Admin/Data API 활성화 필요  
   - 2026-12-13 스모크: 서버 Redirect/인가 URL OK · **아직 GA4 연결 없음** · Ads/GSC 토큰으로는 Analytics 403(스코프 부족) → `/oauth/ga4/start`로 별도 연결 필요  
   - X Ads: OAuth2 PKCE (`offline.access users.read ads.read`) · 광고계정 선택 · 캠페인 통계/집행중 보드  
   - X Developer Portal Callback `{APP_BASE_URL}/oauth/x/callback` · 서버 `X_CLIENT_ID`/`X_CLIENT_SECRET` · Ads API Access Form 승인 필요  
   - TikTok: Marketing API v1.3 OAuth · 광고주 선택 · 캠페인 리포트/집행중 보드  
   - TikTok Portal Redirect `{APP_BASE_URL}/oauth/tiktok/callback` · 서버 `TIKTOK_APP_ID`/`TIKTOK_APP_SECRET`  

4. **Phase 4 Meta 공개** (맨 마지막)  
5. 결제 (100명 이후)  

**알림 (메일·슬랙)**  
- 주기: **30분마다** 점검 (`*/30` cron)  
- 흐름: 점검 → 이상(시작/종료/급변 등)이 **새로** 잡히면 메일/슬랙 (이상 없으면 발송 없음)  
- 감지: 캠페인 시작/종료(diff), 집행 0건, 지출 ±50% 급변, 클릭↓·비용 유지  
- 전달: SMTP + `report_email_recipients` · Slack OAuth Incoming Webhook(`alert_slack_webhooks`, 리포트의 Slack에 추가)  
- 실행: `python scripts/send_alerts.py` (`--no-send` 감지만)  
- 보류: 카카오 알림톡(중계사)  
- 사용자 증가 시: 유료화·쿼터에 맞춰 간격 조정 가능


**국내 매체 API 메모 (2026-03 확인)**  
- 네이버 검색광고: Open API **있음** (광고주센터 라이선스·비밀키). 다만 상품 범위·연동 UX는 별도 검토.  
- 카카오모먼트: Open API **있음**. 공식 입장상 **제3자 SaaS 연동은 비지원**에 가깝고, 광고주가 직접 비즈앱·비즈니스 인증해야 해서 멀티테넌트 제품으로 붙이기 어려움.  
- 따라서 제품 차별 확장은 **X·TikTok(+GA4)** 우선. 네이버는 여력 있을 때 재검토.

1. **Phase 6** 남은 운영자 확인: Google 연동 → 대시보드 데이터 1회  
2. Google OAuth/브랜드 검증 메일 오면 대응 (이미 제출·검토 중)  
3. **Phase 4 Meta는 맨 마지막**

---

## Phase 4 — Meta 공개 점검 `[콘솔 검수 진행]`

상세: [`docs/phase4-meta-live.md`](phase4-meta-live.md) · 팩 출력 `scripts/print_meta_review_pack.py`

- [ ] Meta 앱 **Live** + `ads_read` / `business_management` Advanced Access 검수
- [ ] Business Verification (+ 필요 시 Access Verification)
- [x] 프로덕션 콜백: `https://adpulse.coreset.im/oauth/meta/callback` (서버 `APP_BASE_URL` 확인)
- [x] 서버 `META_APP_ID` / `META_APP_SECRET` 설정됨 · 연동 UI(`/connections`) 노출
- [x] OAuth 연결 시 장기 토큰(~60일) 자동 교환 · 무효 시 재연결 UX
- [x] 2026-12-16 스모크: Meta 재연결·계정 선택·Insights 호출 OK (집행 없으면 0행 정상)


---

## Phase 5 — 보안·운영 `[완료]`

- [x] HTTPS·HSTS (`adpulse.coreset.im`)
- [x] 보안 헤더 (nosniff / SAMEORIGIN / Referrer-Policy / Permissions-Policy)
- [x] `.gitignore`에 `.env`·키·DB·백업 제외 (로테이션은 운영 필요 시)
- [x] SQLite 백업 cron (`backup_sqlite.py` 매일 03:15)
- [x] SEO 일일 수집 cron (`collect_seo_daily.py` 매일 04:30)
- [x] 로그인/가입/비번재설정 rate limit
- [x] 가입 시 비밀번호 확인 + 이메일 인증 강제 (미인증 로그인/앱 사용 차단)
- [x] 이메일 인증·비번 재설정 실메일 스모크 (운영자 확인)
- [x] 배포 규칙: 커밋 → 푸시 → Oracle

---

## Phase 6 — 출시 게이트 (Go / No-Go) `[진행]`

- [x] `/privacy`, `/terms`, `/support` 공개 200
- [x] Google OAuth Production + **검증 검토 중** → 오픈 베타 임시 정책(고급→계속 안내) 합의
- [x] 신규 가입 → Google 연동 → 대시보드 데이터 1회 성공 (운영자 스모크 · Meta 후순위)
  - 2026-12-13: user `cokwcc@gmail.com` Google connected · 실수집 OK (예: 2026-11-18 ₩20,109)
  - MCC(`2674068803`) 선택 시 metrics 실패하던 문제 → 매니저 계정 스킵 + login-customer 재시도로 수정 (`a6c55a5`)
  - 최근일(12/10~12) 0건은 해당일 집행 없음(에러 아님). 집행중 보드 0건도 동일
- [x] 토큰 만료 재연결 UX
- [x] 백업 cron + 1회 스모크 / 로그인·공개 URL 확인
- [x] 가입 인증·비밀번호 찾기 실메일 확인
- [ ] 일반 계정에서 “테스트 중 앱” 경고 없음 (Google 검증 완료 후)
- [x] Google Ads API 액세스 레벨: Explorer 확인
- [x] 콘솔 duckdns Authorized domain / Redirect URI 삭제

---

## 실행 순서

```
Phase 1~3 완료
→ Phase 2 검증 검토 중
→ duckdns 레거시 정리 완료
→ Phase 5 완료
→ Phase 6 Go (운영자 스모크·Ads API)
→ Phase 4 Meta (마지막)
```

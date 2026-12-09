# AdOps Assistant 공개 출시 페이즈 (1~6)

목표: 일반 사용자가 `https://adpulse.coreset.im`에서  
**가입 → 광고 연동(경고 최소화) → 대시보드 사용**.  
결제는 보류(오픈 베타).  
(구 주소 `kwccadops.duckdns.org` → 신규 도메인으로 이전)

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
- [ ] 로고 이미지 파일 (동의화면·파비콘)
- [ ] Google 동의화면 문구·영상 제출

---

## Phase 2 — Google Cloud 공개 설정 `[앱 준비 완료 · 콘솔/브랜딩 진행]`

블로커에 가깝습니다. 코드만으로는 “테스트 중/확인되지 않은 앱” 경고를 없앨 수 없습니다.

앱 측(구현)

- [x] 검증 제출용 팩(문서·스크립트·공개 지원 페이지) 제공
- [x] `/support` 공개
- [x] Redirect URI / scope / 정책 URL 문서화·팩 출력 스크립트
- [x] 연동 페이지에 검증 전 임시 안내
- [x] 소유 도메인 전환 필요성 안내 (duckdns 공용 도메인 주의)

운영자(브랜딩·콘솔) ← 지금 여기서 진행

- [ ] OAuth 동의 화면: External + **In production**
- [ ] 앱 이름·로고·홈·지원 메일·개인정보·약관 URL 입력
- [ ] Authorized domains 소유 확인(가능하면 자체 도메인)
- [ ] Redirect: `https://adpulse.coreset.im/oauth/google/callback` (+ `/oauth/gsc/callback`)
- [ ] Scope 등록: `https://www.googleapis.com/auth/adwords` (+ openid/email/profile)
- [ ] **앱 검증(Verification)** 제출 + 데모 영상(비공개 YouTube)
- [ ] Google Ads API 액세스 레벨 점검(Explorer → 필요 시 Basic)

상세 체크리스트: [`docs/phase2-google-oauth.md`](./phase2-google-oauth.md)

---

## Phase 3 — 앱 공개 UX/기능 `[앱 항목 완료 · Phase 2와 병렬]`

검증과 병렬 가능.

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

## 지금 운영자 할 일 (Phase 2 · 도메인 이전 후)

운영 URL: **`https://adpulse.coreset.im`** (HTTPS·`APP_BASE_URL` 적용됨)

앱 쪽 Phase 3 체크는 끝났습니다. 공개 출시 블로커는 **Google Cloud 콘솔 URL을 새 도메인으로 맞추는 것**입니다.

1. [Credentials](https://console.cloud.google.com/apis/credentials?project=adops-assistant-514312)  
   - Redirect URI **추가**(duckdns는 당분간 유지 가능):  
     - `https://adpulse.coreset.im/oauth/google/callback`  
     - `https://adpulse.coreset.im/oauth/gsc/callback`  
     - (Meta 쓰면) `https://adpulse.coreset.im/oauth/meta/callback`  
2. [브랜딩](https://console.cloud.google.com/auth/branding?project=adops-assistant-514312)  
   - 홈/개인정보/약관/지원 → `https://adpulse.coreset.im/...`  
   - Authorized domain: `coreset.im`  
3. Search Console에서 `adpulse.coreset.im` 또는 `coreset.im` 소유 확인  
4. 검증 제출 + 데모 영상 — 상세: [`phase2-google-oauth.md`](./phase2-google-oauth.md)

---

## Phase 4 — Meta 공개 점검 `[대기]`

- [ ] Meta 앱 Live / `ads_read` 등 검수 상태
- [ ] 프로덕션 콜백만 노출
- [ ] 장기 토큰 안내 유지

---

## Phase 5 — 보안·운영 `[대기]`

- [ ] HTTPS·(가능하면) HSTS
- [ ] 시크릿 로테이션, Git 시크릿 없음
- [ ] SQLite 백업 cron 확인
- [ ] 로그인/가입 rate limit
- [ ] 이메일 인증·비번 재설정 실메일 스모크
- [ ] 배포 규칙: 커밋 → 푸시 → Oracle

---

## Phase 6 — 출시 게이트 (Go / No-Go) `[대기]`

- [ ] `/privacy`, `/terms` 공개 (Phase 1 완료)
- [ ] Google OAuth Production + 검증 완료(또는 임시 오픈 정책 합의)
- [ ] 신규 가입 → Google/Meta 연동 → 대시보드 데이터 1회 성공
- [ ] 토큰 만료 재연결 UX
- [ ] 백업·로그인·메일 리포트 스모크
- [ ] 일반 계정에서 “테스트 중 앱” 경고 없음

---

## 실행 순서

```
Phase 1 완료
→ Phase 2 (콘솔·검증) + 브랜딩 준비 병렬
→ Phase 3 UX (검증 대기 중 병렬)
→ Phase 4 Meta
→ Phase 5 운영
→ Phase 6 Go
```

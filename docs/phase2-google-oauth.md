# Phase 2 — Google OAuth 검증 체크리스트

앱 구현은 정책 URL·콜백·스코프를 맞춰 두고,  
**동의 화면 Production 게시 + 검증 제출**은 Google Cloud 콘솔에서 합니다.

공식 참고

- [Restricted scope verification](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification)
- [OAuth policy compliance](https://developers.google.com/identity/protocols/oauth2/production-readiness/policy-compliance)
- [Secure Google Ads credentials](https://developers.google.com/google-ads/api/docs/productionize/secure-credentials)

---

## 콘솔에 그대로 넣을 값

| 항목 | 값 |
|------|-----|
| 앱 이름(동의화면) | `AdPulse` (부제: AI Assistant) |
| 앱 홈페이지 | `https://kwccadops.duckdns.org` |
| 개인정보 처리방침 | `https://kwccadops.duckdns.org/privacy` |
| 이용약관 | `https://kwccadops.duckdns.org/terms` |
| 지원 / 문의 | `https://kwccadops.duckdns.org/support` · `cokwcc@gmail.com` |
| Redirect URI | `https://kwccadops.duckdns.org/oauth/google/callback` |
| Redirect URI (Search Console) | `https://kwccadops.duckdns.org/oauth/gsc/callback` |
| Scope (Search Console, 별도 연동) | `https://www.googleapis.com/auth/webmasters.readonly` |
| Scope (코드와 동일) | `https://www.googleapis.com/auth/adwords` |
| 추가 스코프 | `openid` `email` `profile` |

로컬 확인:

```powershell
cd "c:\kwccproject\ai agent"
.\.venv\Scripts\python.exe scripts\print_oauth_verification_pack.py
```

---

## 운영자 작업 순서

1. [OAuth 동의 화면](https://console.cloud.google.com/apis/credentials/consent)
2. User type: **External**
3. 앱 정보: 이름·지원 메일·로고(브랜딩) 입력
4. 앱 도메인: 홈/개인정보/약관 도메인 등록
5. **Publishing status → In production**
6. Data Access에 위 scope 전부 등록 (코드와 불일치 시 “미확인 앱” 경고)
7. Credentials에 Redirect URI 등록
8. Verification 제출
   - 비공개(Unlisted) YouTube 데모: 로그인 → Google 연결 → 동의 → 대시보드에 광고 데이터
   - scope 사용 목적: “이용자 Google Ads 계정 성과를 읽어 대시보드·리포트에 표시(읽기)”
9. Google Ads API Center에서 액세스 레벨 확인

---

## 중요: 도메인 소유

Google은 홈/개인정보/약관/리다이렉트에 쓰인 도메인의 **소유 확인(Search Console)** 을 요구합니다.

`kwccadops.duckdns.org`는 **duckdns.org 공용 도메인**이라 소유 확인이 막힐 수 있습니다.  
막히면 브랜딩과 함께 **자체 도메인**(예: `adops.내도메인.com`)으로 `APP_BASE_URL`·리다이렉트·정책 URL을 옮기는 것이 Phase 2 선행 조건이 됩니다.

---

## 검증 전 사용자 경험

- 테스트 사용자는 계속 추가 가능
- 일반 계정은 “확인되지 않은 앱 / 테스트 중” 경고가 **남을 수 있음**
- 오픈 베타 카피에 “Google 연동 승인 절차 진행 중”을 넣을지 Phase 3에서 반영

---

## 완료 정의

- [ ] Production 게시
- [ ] 검증 접수(또는 완료)
- [ ] 테스트 외 계정으로 연동 시 위험 경고 없음(완료 기준) / 접수만이면 임시 오픈 정책 합의

# 에이전트 API 계획 (초안)

뮤즈·피클 같은 개인 AI 에이전트에서 AdPulse 광고 성과를 확인할 수 있게 하는 작업의 초안이다. 웹앱을 없애는 것이 아니라, 매일 보는 일을 에이전트로 옮기고 웹은 가입·연동·설정·결제용으로 남기는 구조를 전제로 한다.

## 현재 상태 (2026-12-24 확인)

- 내부용 `/api/metrics`, `/api/active-ads`, `/api/chat`이 있으나 로그인 세션 기반이라 외부 에이전트가 그대로 쓸 수 없다.
- collectors와 OAuth 경로에는 Meta·Google Ads·Search Console 외에 GA4·X·TikTok도 들어 있다.
- 에이전트용 개인 API 토큰과 MCP는 아직 없다.

## 원칙

- 조회 전용으로 시작한다. 광고 수정·예산 변경 같은 쓰기 작업은 넣지 않는다.
- 토큰은 해시로 저장하고, 발급 직후 한 번만 보여준다.
- 토큰마다 권한 범위(scope), 만료일, 마지막 사용 시각을 두고 언제든 폐기할 수 있게 한다.
- 모든 조회는 토큰 소유자의 `user_id` 범위로 격리한다.
- 호출 제한(rate limit)과 사용 기록을 남긴다.

## 1단계: 조회 전용 API (구현됨, 2026-12-24)

인증: `Authorization: Bearer adp_...`

- `GET /api/v1/agent/connections` — 연동된 채널과 상태
- `GET /api/v1/agent/metrics?start=YYYY-MM-DD&end=YYYY-MM-DD` — 기간별 성과 (기존 `/api/metrics` 로직 재사용)
- `GET /api/v1/agent/active-ads` — 진행 중 광고 (기존 `/api/active-ads` 로직 재사용)
- `GET /api/v1/agent/summary?days=7` — 에이전트가 바로 읽어줄 수 있는 요약

설정 화면에 토큰 발급·목록·폐기를 추가한다.

## 2단계: MCP 껍데기

API 위에 에이전트용 도구로 감싼다.

- `get_connections_status`
- `get_metrics`
- `get_active_ads`
- `get_summary`

`ask_adpulse`(기존 채팅 질의 재사용)는 AI 비용이 나가므로 포함 여부를 따로 정한다.

## 3단계: 실제 연결 테스트

- 뮤즈에서 토큰으로 연결해 "어제 광고 어땠어?"가 되는지 확인한다.
- 피클은 연결 방식(API/MCP/브라우저 로그인 중 무엇을 받는지)을 확인한 뒤 맞춘다.

## 결정된 기본값 (구현 기준)

- 토큰 기본 만료 90일 (30/90/365일 선택 가능), 활성 토큰 최대 10개
- 개인 토큰만. 팀 토큰은 필요해지면 추가
- `ask_adpulse`는 1단계에서 제외 (AI 비용 때문)
- 토큰 발급은 계정 설정 화면에서, 폐기·마지막 사용 시각 표시

## 미결정

- 무료 베타에 에이전트 API를 포함할지, 유료 기능으로 둘지 (현재는 로그인한 모든 사용자에게 열려 있음)
- `ask_adpulse` 포함 여부와 호출당 비용 처리

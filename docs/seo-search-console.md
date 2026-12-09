# SEO 검색 노출 (Google Search Console)

AdPulse에서 운영 사이트·블로그·가게 페이지의 **오가닉 검색 성과**를 추적합니다.

## 사용자 흐름

1. [Google Search Console](https://search.google.com/search-console)에 속성 추가·소유 확인
2. AdPulse **계정 연동** → Search Console 연결 (`/oauth/gsc/start`)
3. 추적할 속성(사이트) 선택
4. **검색 노출** (`/seo`)에서 키워드 추가·일일 표 확인·조치 할 일 생성

## OAuth / Google Cloud

- 기존 Google OAuth 클라이언트(`GOOGLE_ADS_CLIENT_ID` / `SECRET`)를 재사용합니다.
- Scope: `https://www.googleapis.com/auth/webmasters.readonly` (+ openid email profile)
- Redirect URI 추가 필요:

  `https://adpulse.coreset.im/oauth/gsc/callback`

  로컬: `http://localhost:8000/oauth/gsc/callback`

- Ads 연동(`/oauth/google/*`)과 **별도 플로우**입니다. platform 키: `google_search_console`

## 일일 수집 (cron)

GSC Search Analytics는 보통 **2~3일 지연**됩니다. 기본 기준일은 D-3입니다.

```bash
cd /home/ubuntu/AdOpsAssistant
./.venv/bin/python scripts/collect_seo_daily.py
# 특정일
./.venv/bin/python scripts/collect_seo_daily.py --date 2026-03-05
```

권장 crontab (서버 로컬 시각, 예: 매일 07:10):

```cron
10 7 * * * cd /home/ubuntu/AdOpsAssistant && ./.venv/bin/python scripts/collect_seo_daily.py >> /home/ubuntu/AdOpsAssistant/logs/seo_daily.log 2>&1
```

UI의 **지금 동기화**로도 동일 API를 호출합니다.

## 데이터

| 테이블 | 역할 |
|--------|------|
| `seo_sites` | 연결된 GSC 속성 |
| `seo_tracked_keywords` | 추적 검색어·목표 URL |
| `seo_keyword_daily` | 일별 노출·클릭·CTR·순위 |
| `seo_query_insights` | 28일 쿼리 캐시(발굴) |
| `seo_actions` | 조치 기록(+ tasks 연동) |

## 화면 컬럼

검색도구 | 검색어 | 노출수 | 클릭수 | 클릭률 | 평균순위 | 조치할일

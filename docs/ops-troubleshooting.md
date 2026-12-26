# 운영 문제 진단 가이드

문제가 생겼을 때 추측부터 하지 말고 아래 순서로 증거를 모은다.

## 1. 구조화 로그부터 본다

앱은 한 줄 JSON 로그를 stdout으로 낸다 (`app/services/logging_setup.py`).
운영 서버에서는 systemd 저널에서 확인한다.

```bash
journalctl -u adops -n 200 --no-pager
journalctl -u adops --since "1 hour ago" --no-pager | grep '"level": "ERROR"'
journalctl -u adops --since "1 hour ago" --no-pager | grep 'unhandled_exception'
```

로그 필드:

- `event`: `http_request`, `unhandled_exception`, `startup_collect_skipped`
- `method`, `path`, `status`, `duration_ms`: 어떤 요청이 얼마나 걸려 어떤 상태로 끝났는지
- `exception`: 처리 안 된 예외의 트레이스백

토큰·쿠키·요청 본문은 로그에 남기지 않는다. 허용 필드만 출력된다.

## 2. 최근 변경을 1순위 용의자로 둔다

- 배포 직후 멀쩡했어도 재시작·예약 작업 시점에 터질 수 있다.
- 최근 머지·배포 파일 목록과 장애 시작 시각을 대조한다.
- 시작 시 마이그레이션은 재시작 반복에도 안전해야 한다. 고아 행·중복·옛 스키마 모양으로 테스트한다.

## 3. 상태를 나눠서 보고한다

- 확인한 것: 서비스 상태, 헬스 응답, 로그에서 본 예외
- 아직 모르는 것: 로그에 없는 원인 가설은 가설이라고 말한다
- 복구: 백업 위치와 되돌리는 방법, 재시작 후 헬스 재확인까지

## 4. 테스트로 재현한다

- 장애를 만든 데이터 모양을 테스트에 추가하고, 고친 뒤 그 테스트가 통과하는지 본다.
- 전체 테스트: `.venv/bin/python -m pytest tests/ -q`

## 확장안

- Sentry 같은 오류 수집 서비스는 아직 붙이지 않았다. 구조화 로그로 충분한 규모이며, 사용자가 늘어 오류를 놓치는 단계가 되면 개인정보 스크러빙 설정과 함께 검토한다.

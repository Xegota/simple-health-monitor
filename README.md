# Website Health Monitoring System

Flask 기반의 간단하고 실용적인 웹사이트 모니터링 시스템입니다.

## 🎯 주요 기능

- **정적/동적 리소스 이중 체크**: 이미지 로드 + DB 연결 확인
- **실시간 모니터링 대시보드**: 3열 그리드 레이아웃으로 한눈에 파악
- **자동 알림**: 연속 실패 시 자동 경고
- **히스토리 관리**: 최근 100개 체크 기록 보관
- **스레드 안전**: threading.Lock으로 동시성 보장
- **업무시간 자동 운영**: 크론탭으로 스케줄링

## 🏗️ 아키텍처

```
├── app.py                  # Flask 백엔드 (헬스체크 로직)
├── templates/
│   └── index.html          # 모니터링 대시보드 UI
├── start_monitor.sh        # 시작 스크립트
├── stop_monitor.sh         # 중지 스크립트
└── requirements.txt        # Python 의존성
```

**동작 원리:**
1. Flask Threading으로 백그라운드 워커 실행
2. 15초마다 서비스 헬스체크 (정적 리소스 → DB 연결)
3. OR 로직으로 효율적 체크 (서버 다운 시 DB 체크 스킵)
4. 상태를 메모리에 저장 (최근 100개)
5. 웹 대시보드에서 실시간 조회

## 📦 설치

### 1. 의존성 설치

```bash
pip install -r requirements.txt
```

또는

```bash
pip install Flask requests gunicorn
```

### 2. 설정 수정

`app.py` 파일에서 모니터링할 서비스 설정:

```python
SERVICES_TO_CHECK = {
    "서비스명": "https://example.com/static-resource.png",
}

DYNAMIC_PAGES = {
    "서비스명": "https://example.com/dynamic-page",
}

DB_ERROR_PATTERN = "오류가 발생했습니다"  # DB 오류 패턴
CHECK_INTERVAL = 15  # 체크 주기 (초)
FAILURE_THRESHOLD = 3  # 알림 임계값 (연속 실패 횟수)
```

## 🚀 실행

### 개발 환경

```bash
python3 app.py
```

웹 브라우저에서 `http://localhost:15000` 접속

### 프로덕션 환경

#### 방법 1: Shell 스크립트 사용

```bash
# 시작
chmod +x start_monitor.sh
./start_monitor.sh

# 중지
chmod +x stop_monitor.sh
./stop_monitor.sh

# 로그 확인
tail -f monitor.log
```

#### 방법 2: Gunicorn 사용 (권장)

```bash
gunicorn -w 2 -b 0.0.0.0:15000 app:app
```

### 크론탭 자동 운영

업무시간(07:00-19:00)에만 자동 실행:

```bash
crontab -e
```

```
0 07 * * * /path/to/start_monitor.sh
0 19 * * * /path/to/stop_monitor.sh
```

## 📊 사용법

### 웹 대시보드

1. **서비스 패널**: 각 서비스의 현재 상태 (온라인/경고/다운)
2. **응답 시간**: 마지막 체크의 응답 속도
3. **상태 코드**: HTTP 상태 코드 (200, 404, 500 등)
4. **히스토리 테이블**: 최근 5개 체크 결과

### API 엔드포인트

```bash
# 현재 상태 조회
curl http://localhost:15000/api/status

# 헬스체크 (로드밸런서용)
curl http://localhost:15000/health
```

## ⚙️ 설정 커스터마이징

### 체크 간격 조정

```python
CHECK_INTERVAL = 60  # 15초 → 60초로 변경 (부하 감소)
```

### 히스토리 크기 조정

```python
max_history_size = 200  # 100개 → 200개로 증가
```

### 타임아웃 조정

```python
requests.get(url, timeout=10)  # 5초 → 10초로 증가
```

## 🔍 트러블슈팅

### 포트 충돌

```bash
# 15000 포트가 사용 중일 때
app.run(debug=True, host='0.0.0.0', port=16000)
```

### 로그 확인

```bash
# 실시간 로그
tail -f monitor.log

# 최근 100줄
tail -n 100 monitor.log

# 에러만 필터링
grep -i error monitor.log
```

### 프로세스 강제 종료

```bash
# PID 찾기
ps aux | grep "python3 app.py"

# 종료
kill -9 <PID>
```

## 📈 성능 최적화

### 권장 설정

- **체크 간격**: 60-120초 (15초는 과도함)
- **타임아웃**: 10초
- **워커 수** (Gunicorn): 2-4개
- **히스토리 크기**: 100-200개

### 부하 계산

```
체크 간격 15초 = 시간당 240회 요청
체크 간격 60초 = 시간당 60회 요청 (75% 감소!)
```

## 🛡️ 보안

### 프로덕션 배포 시 주의사항

1. **debug 모드 끄기**
   ```python
   app.run(debug=False, ...)
   ```

2. **방화벽 설정**
   - 사내 네트워크만 접근 허용
   - 불필요한 포트 차단

3. **HTTPS 사용** (Nginx 리버스 프록시)
   ```nginx
   server {
       listen 443 ssl;
       location / {
           proxy_pass http://127.0.0.1:15000;
       }
   }
   ```

## 🎓 확장 아이디어

### Slack 알림 추가

```python
import requests

def send_slack_alert(message):
    webhook_url = "YOUR_SLACK_WEBHOOK_URL"
    requests.post(webhook_url, json={'text': message})

# check_service() 함수에서 호출
if status['alert']:
    send_slack_alert(f"[모니터링] {status['alert']}")
```

### 로그 로테이션

```python
from logging.handlers import RotatingFileHandler

handler = RotatingFileHandler('monitor.log', maxBytes=10*1024*1024, backupCount=5)
```

### 상태 영속화 (DB 저장)

```python
import sqlite3

# 체크 결과를 SQLite에 저장
conn = sqlite3.connect('monitoring.db')
```

## 📜 라이선스

MIT License

## 🙏 크레딧

- **작성자**: AI 외주 + 인간 감독 😄
- **운영 기간**: 1년+ (검증 완료)
- **사용 사례**: 사내 웹사이트 모니터링

## 🔗 관련 링크

- [Flask 공식 문서](https://flask.palletsprojects.com/)
- [Requests 라이브러리](https://requests.readthedocs.io/)
- [Gunicorn 문서](https://gunicorn.org/)

---

**💡 TIP**: 이론적으로 완벽한 코드보다 "잘 돌아가는 코드"가 좋은 코드입니다!

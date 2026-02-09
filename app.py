from flask import Flask, render_template, jsonify
import threading
import time
import requests
from datetime import datetime

app = Flask(__name__)
app.config['TEMPLATES_AUTO_RELOAD'] = True  # 템플릿 자동 리로드 활성화
app.config['JSON_AS_ASCII'] = False  # JSON 응답에서 비-ASCII 문자 허용

# 설정값: 모니터링할 서비스 목록
SERVICES_TO_CHECK = {
    "Example Service": "https://example.com/images/logo.png",
    "My Website": "https://mysite.com/static/favicon.ico",
}

# 각 서비스의 동적 페이지 설정 (DB 연결 확인용)
DYNAMIC_PAGES = {
    "Example Service": "https://example.com/api/health",
    "My Website": "https://mysite.com/status",
}

# DB 오류 감지 패턴 설정
DB_ERROR_PATTERN = "오류가 발생했습니다"  # 공통 오류 메시지 패턴

CHECK_INTERVAL = 30  # 15초마다 체크
FAILURE_THRESHOLD = 3  # 3회 연속 실패 시 알림 발생

# 상태 변수
status_history = {service_name: [] for service_name in SERVICES_TO_CHECK}  # 서비스별 상태 기록
consecutive_failures = {service_name: 0 for service_name in SERVICES_TO_CHECK}  # 서비스별 연속 실패 횟수
is_system_down = {service_name: False for service_name in SERVICES_TO_CHECK}  # 서비스별 다운 상태
status_lock = threading.Lock()  # 스레드 안전을 위한 락
max_history_size = 100  # 서비스당 최대 기록 보관 수

def check_db_connection(service_name):
    """DB 연결 상태를 확인하는 헬퍼 함수
    
    Args:
        service_name: 확인할 서비스 이름
        
    Returns:
        튜플: (db_status, db_connection_error, error_type)
            - db_status: 상태 설명 문자열
            - db_connection_error: 오류 있음 여부(True/False)
            - error_type: 오류 유형 코드
    """
    try:
        # 서비스에 동적 페이지가 정의되어 있지 않으면 확인 불가
        if service_name not in DYNAMIC_PAGES:
            return "확인 불가", False, None
            
        dynamic_url = DYNAMIC_PAGES[service_name]
        dynamic_response = requests.get(dynamic_url, timeout=5)
        
        # 응답 코드에 따른 분류
        if dynamic_response.status_code == 404:
            # 404는 경로 오류로 분류
            return "경로 오류", True, "path_error"
        elif dynamic_response.status_code != 200:
            # 200이 아닌 다른 HTTP 오류
            return f"HTTP {dynamic_response.status_code}", True, "http_error"
            
        # 응답 내용에 오류 메시지가 있는지 확인
        if DB_ERROR_PATTERN in dynamic_response.text and "OTP" not in dynamic_response.text:
            # DB 연결 오류 발견
            return "연결 오류", True, "db_error"
            
        # 모든 검사 통과 - 정상 상태
        return "정상", False, None
            
    except requests.RequestException as e:
        # 요청 자체가 실패한 경우
        return f"접속 불가: {str(e)[:50]}", True, "connection_error"

def check_service(service_name, url):
    """개별 서비스 헬스체크 수행 - OR 로직 기반 최적화된 흐름"""
    global consecutive_failures, is_system_down, status_history
    
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    try:
        # 1. 정적 리소스(이미지) 확인 - 첫 번째 검사
        start_time = time.time()
        static_response = requests.get(url, timeout=5)
        response_time = time.time() - start_time
        
        # 서버가 응답하지 않는 경우 - 가장 심각한 문제 먼저 확인
        if static_response.status_code != 200:
            with status_lock:
                consecutive_failures[service_name] += 1
                
            status = {
                'timestamp': timestamp,
                'status_code': static_response.status_code,
                'message': f"HTTP {static_response.status_code} 오류",
                'response_time': f"{response_time:.3f}초",
                'success': False,
                'db_status': '확인 불가',  # 서버가 다운되면 DB 확인 불가
                'error_type': 'server_down',
                'consecutive_failures': consecutive_failures[service_name]
            }
            
            with status_lock:
                if consecutive_failures[service_name] >= FAILURE_THRESHOLD and not is_system_down[service_name]:
                    status['alert'] = f"시스템 다운! {consecutive_failures[service_name]}회 연속 실패"
                    is_system_down[service_name] = True
        
        # 서버는 응답하지만 다른 문제가 있는지 확인
        else:
            # 2. DB 연결 상태 확인 - 두 번째 검사
            db_status, db_connection_error, error_type = check_db_connection(service_name)
            
            # DB 연결에 문제가 있는 경우
            if db_connection_error:
                with status_lock:
                    consecutive_failures[service_name] += 1
                    
                # 오류 유형에 따른
                error_message = '알 수 없는 오류'
                if error_type == 'db_error':
                    error_message = 'DB 연결 오류'
                elif error_type == 'path_error':
                    error_message = '경로 오류'
                elif error_type == 'http_error':
                    error_message = f"HTTP 오류: {db_status}"
                elif error_type == 'connection_error':
                    error_message = '접속 불가'
                
                status = {
                    'timestamp': timestamp,
                    'status_code': 200,  # 서버 자체는 정상
                    'message': error_message,
                    'response_time': f"{response_time:.3f}초",
                    'success': False,  # DB 연결 오류는 실패로 간주
                    'db_status': db_status,
                    'error_type': error_type,
                    'consecutive_failures': consecutive_failures[service_name]
                }
                
                with status_lock:
                    if consecutive_failures[service_name] >= FAILURE_THRESHOLD and not is_system_down[service_name]:
                        alert_message = "시스템 다운!"
                        if error_type == 'db_error':
                            alert_message = "DB 연결 문제!"
                        elif error_type == 'path_error':
                            alert_message = "경로 오류!"
                            
                        status['alert'] = f"{alert_message} {consecutive_failures[service_name]}회 연속 실패"
                        is_system_down[service_name] = True
            
            # 3. 모든 검사를 통과 - 모든 것이 정상인 경우
            else:
                status = {
                    'timestamp': timestamp,
                    'status_code': 200,
                    'message': 'OK',
                    'response_time': f"{response_time:.3f}초",
                    'success': True,
                    'db_status': db_status,
                    'error_type': None,
                    'consecutive_failures': consecutive_failures[service_name]
                }
                
                with status_lock:
                    if consecutive_failures[service_name] > 0:
                        status['message'] = f"{consecutive_failures[service_name]}회 실패 후 복구됨"
                    
                    # 성공 시 카운터 초기화
                    consecutive_failures[service_name] = 0
                    
                    if is_system_down[service_name]:
                        status['alert'] = "시스템이 복구되었습니다!"
                        is_system_down[service_name] = False
    
    except requests.RequestException as e:
        # 연결 자체가 실패한 경우
        with status_lock:
            consecutive_failures[service_name] += 1
            
        status = {
            'timestamp': timestamp,
            'status_code': 0,
            'message': f"연결 오류: {str(e)[:100]}",
            'response_time': "N/A",
            'success': False,
            'db_status': '확인 불가',
            'error_type': 'connection_error',
            'consecutive_failures': consecutive_failures[service_name]
        }
        
        with status_lock:
            if consecutive_failures[service_name] >= FAILURE_THRESHOLD and not is_system_down[service_name]:
                status['alert'] = f"시스템 다운! {consecutive_failures[service_name]}회 연속 실패"
                is_system_down[service_name] = True
    
    # 상태 기록 업데이트
    with status_lock:
        status_history[service_name].append(status)
        # 최근 기록만 유지
        if len(status_history[service_name]) > max_history_size:
            status_history[service_name].pop(0)
    
    return status

def perform_health_check():
    """모든 서비스에 대한 헬스체크 수행"""
    results = {}
    
    for service_name, url in SERVICES_TO_CHECK.items():
        results[service_name] = check_service(service_name, url)
    
    return results

def health_check_worker():
    """백그라운드에서 정기적으로 헬스체크 수행"""
    while True:
        perform_health_check()
        time.sleep(CHECK_INTERVAL)

@app.route('/')
def index():
    """메인 모니터링 페이지 렌더링"""
    try:
        return render_template('index.html', 
                           services=SERVICES_TO_CHECK,
                           interval=CHECK_INTERVAL,
                           threshold=FAILURE_THRESHOLD)
    except UnicodeDecodeError as e:
        return f"템플릿 파일 인코딩 오류: {str(e)}<br>templates 폴더의 index.html 파일이 UTF-8로 저장되었는지 확인하세요."

@app.route('/api/status')
def status():
    """현재 상태 및 기록을 제공하는 API 엔드포인트"""
    with status_lock:
        # 각 서비스별 현재 상태 구성
        current_statuses = {}
        for service_name in SERVICES_TO_CHECK:
            if status_history[service_name]:
                current_statuses[service_name] = status_history[service_name][-1]
        
        return jsonify({
            'services': current_statuses,
            'history': status_history,
            'config': {
                'urls': SERVICES_TO_CHECK,
                'dynamic_pages': DYNAMIC_PAGES,
                'interval': CHECK_INTERVAL,
                'threshold': FAILURE_THRESHOLD
            }
        })



@app.route('/api/health',methods=['GET','POST'])
def health_simple():
    log_path = '/data/allsp_report/saasmonitoring/postlog'

    if request.method == 'POST':
        # POST 본문 읽기
        body = request.get_data(as_text=True).strip()

        # 현재 시간
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # 한 줄로 포맷
        log_line = f"{timestamp} | {body.replace(chr(10), ' | ')}"

        # 로그 파일에 저장
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(log_line + '\n')

        return 'OK', 200

    else:
        # GET 요청일 경우 테스트 메시지 반환
        return 'POST 방식으로 데이터를 보내주세요.\n', 200
	
    return line, 200, {'Content-Type': 'text/plain; charset=utf-8'}



def start_background_worker():
    """백그라운드 헬스체크 스레드 시작"""
    worker_thread = threading.Thread(target=health_check_worker, daemon=True)
    worker_thread.start()

if __name__ == '__main__':
    # 백그라운드 헬스체크 워커 시작
    start_background_worker()
    
    # Flask 앱 실행
    app.run(debug=True, host='0.0.0.0', port=15000)

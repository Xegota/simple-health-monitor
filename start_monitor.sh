#!/bin/bash
# start_monitor.sh - 모니터링 시스템 시작 스크립트

# 스크립트가 실행된 디렉토리를 저장
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 로그 파일 경로 설정
LOG_FILE="$SCRIPT_DIR/monitor.log"

# 작업 디렉토리로 이동
cd "$SCRIPT_DIR"

# 이미 실행 중인 프로세스가 있는지 확인
if pgrep -f "python3 app.py" > /dev/null; then
    echo "모니터링 시스템이 이미 실행 중입니다."
    echo "현재 실행 중인 프로세스 PID: $(pgrep -f "python3 app.py")"
    exit 1
fi

# 애플리케이션 시작
echo "모니터링 시스템을 시작합니다..."
nohup python3 app.py > "$LOG_FILE" 2>&1 &

# 프로세스 ID 저장
PID=$!

# 실행 확인
if ps -p $PID > /dev/null; then
    echo "모니터링 시스템이 성공적으로 시작되었습니다. (PID: $PID)"
    echo "로그 파일: $LOG_FILE"

    # PID 파일 생성
    echo $PID > "$SCRIPT_DIR/monitor.pid"
    echo "나중에 중지하려면 다음 명령어를 사용하세요: ./stop_monitor.sh"
else
    echo "모니터링 시스템 시작에 실패했습니다. 로그 파일을 확인해보세요."
    exit 1
fi

#!/bin/bash
# stop_monitor.sh - 모니터링 시스템 중지 스크립트

# 스크립트가 실행된 디렉토리를 저장
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# PID 파일 확인
PID_FILE="$SCRIPT_DIR/monitor.pid"

if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    echo "저장된 모니터링 시스템 프로세스 PID: $PID"

    # 프로세스가 실행 중인지 확인
    if ps -p $PID > /dev/null; then
        echo "모니터링 시스템을 중지합니다..."
        kill $PID
        rm "$PID_FILE"
        echo "모니터링 시스템이 중지되었습니다."
    else
        echo "모니터링 시스템이 이미 중지되었습니다."
        rm "$PID_FILE"
    fi
else
    # PID 파일이 없으면 프로세스 이름으로 검색
    PID=$(pgrep -f "python3 app.py")

    if [ -n "$PID" ]; then
        echo "모니터링 시스템 프로세스 발견: $PID"
        echo "모니터링 시스템을 중지합니다..."
        kill $PID
        echo "모니터링 시스템이 중지되었습니다."
    else
        echo "실행 중인 모니터링 시스템을 찾을 수 없습니다."
    fi
fi

#!/usr/bin/env bash
# Ubuntu 24.04 LTS / Intel x86 환경 셋업 스크립트
# 사용: bash scripts/setup.sh
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

echo "[setup] 프로젝트 루트: $PROJECT_ROOT"

# 1) Python 3.10+ 확인
if ! command -v python3 >/dev/null 2>&1; then
    echo "[setup] python3가 설치되어 있지 않습니다. 다음 명령을 실행해주세요:"
    echo "        sudo apt update && sudo apt install -y python3 python3-venv python3-pip"
    exit 1
fi

PY_VER=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
PY_MAJOR=$(python3 -c 'import sys; print(sys.version_info.major)')
PY_MINOR=$(python3 -c 'import sys; print(sys.version_info.minor)')
if [ "$PY_MAJOR" -lt 3 ] || { [ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 10 ]; }; then
    echo "[setup] Python 3.10 이상이 필요합니다 (현재: $PY_VER)"
    exit 1
fi
echo "[setup] Python $PY_VER 확인 완료"

# 2) venv 생성
if [ ! -d ".venv" ]; then
    echo "[setup] venv 생성 중..."
    python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
echo "[setup] venv 활성화: $(which python)"

# 3) pip 업그레이드 + 의존성 설치
python -m pip install --upgrade pip >/dev/null
python -m pip install -r requirements-dev.txt
echo "[setup] 의존성 설치 완료"

# 4) git 확인
if ! command -v git >/dev/null 2>&1; then
    echo "[setup][경고] git이 설치되어 있지 않습니다. 다음으로 설치:"
    echo "             sudo apt install -y git"
fi

echo ""
echo "[setup] 셋업 완료. 다음 단계:"
echo "        source .venv/bin/activate"
echo "        export ANTHROPIC_API_KEY=\"sk-ant-...\""
echo "        python main.py --help"

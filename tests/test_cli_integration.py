"""main.py CLI 통합 테스트.

실제 API 호출은 모킹하고, git 저장소는 임시 디렉토리에 만든다.
"""
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

# 프로젝트 루트
ROOT = Path(__file__).resolve().parent.parent


def _init_repo(path: Path, with_changes: bool = True):
    """임시 git repo 초기화."""
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.email", "t@t.test"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.name", "test"], cwd=path, check=True)
    (path / "README.md").write_text("# initial\n")
    subprocess.run(["git", "add", "."], cwd=path, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=path, check=True)
    if with_changes:
        (path / "README.md").write_text("# initial\nchanged\n")
        (path / "new.py").write_text("print('x')\n")
        subprocess.run(["git", "add", "."], cwd=path, check=True)


def _run_main(args: list[str], cwd: Path, env: dict | None = None) -> subprocess.CompletedProcess:
    """main.py를 서브프로세스로 실행."""
    cmd = [sys.executable, str(ROOT / "main.py")] + args
    full_env = os.environ.copy()
    if env:
        full_env.update(env)
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=full_env)


# --- 기본 동작 -------------------------------------------------------

def test_cli_no_changes(tmp_path: Path):
    _init_repo(tmp_path, with_changes=False)
    r = _run_main(["commit", "--dry-run"], cwd=tmp_path)
    assert r.returncode == 0
    assert "변경 사항이 없습니다" in r.stderr


def test_cli_not_git_repo(tmp_path: Path):
    r = _run_main(["commit", "--dry-run"], cwd=tmp_path)
    assert r.returncode == 2
    assert "Git 저장소가 아닙니다" in r.stderr


def test_cli_missing_api_key_real_call(tmp_path: Path):
    """API 키 없이 dry-run 아닌 실제 호출 시도 → 명확한 에러."""
    _init_repo(tmp_path)
    env = {"ANTHROPIC_API_KEY": ""}
    # 빈 문자열은 unset 효과를 내기 위해 직접 처리
    r = _run_main(["commit"], cwd=tmp_path, env=env)
    # exit 3 (AIClientError)
    assert r.returncode != 0
    assert "ANTHROPIC_API_KEY" in r.stderr


def test_cli_dry_run_commit(tmp_path: Path):
    _init_repo(tmp_path)
    r = _run_main(["commit", "--dry-run"], cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    # 프롬프트가 출력되어야 함
    assert "[SYSTEM]" in r.stdout
    assert "[USER]" in r.stdout
    assert "Conventional Commits" in r.stdout  # system 프롬프트 일부


def test_cli_dry_run_pr(tmp_path: Path):
    _init_repo(tmp_path)
    r = _run_main(["pr", "--dry-run"], cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert "## Why" in r.stdout
    assert "## What" in r.stdout
    assert "## How to Test" in r.stdout


def test_cli_safe_mode_dry_run(tmp_path: Path):
    _init_repo(tmp_path)
    # 민감 패턴 포함 파일 추가
    (tmp_path / "secrets.txt").write_text(
        "ANTHROPIC_API_KEY=sk-ant-abcdef1234567890ABCDEFXYZ12345678\n"
        "email: leak@example.com\n"
    )
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)

    r = _run_main(["commit", "--dry-run", "--safe-mode"], cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    # safe-mode 로그
    assert "[safe-mode]" in r.stderr
    # 프롬프트(stdout)에 민감정보 원본이 없어야 함
    assert "sk-ant-abcdef1234567890" not in r.stdout
    assert "leak@example.com" not in r.stdout
    # 마스킹 표시 있어야 함
    assert "[MASKED:" in r.stdout


def test_cli_help():
    r = _run_main(["--help"], cwd=ROOT)
    assert r.returncode == 0
    assert "commit" in r.stdout
    assert "pr" in r.stdout

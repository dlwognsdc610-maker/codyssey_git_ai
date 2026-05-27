"""Git 변경 사항 수집 모듈.

git status / git diff 결과를 subprocess로 수집하여 dict 형태로 반환합니다.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


class GitError(Exception):
    """Git 실행 관련 예외."""


@dataclass
class GitChanges:
    """수집된 Git 변경 사항."""
    status: str            # `git status --short` 원본
    diff: str              # `git diff` 원본 (staged + unstaged 통합)
    changed_files: list[str]
    diff_line_count: int
    branch: str

    @property
    def is_empty(self) -> bool:
        return not self.diff.strip() and not self.changed_files


def _run(cmd: list[str], cwd: Path | None = None) -> str:
    """subprocess 헬퍼. 실패 시 GitError 발생."""
    try:
        result = subprocess.run(
            cmd,
            cwd=cwd,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        return result.stdout
    except FileNotFoundError as e:
        raise GitError(f"git 실행 파일을 찾을 수 없습니다: {e}") from e
    except subprocess.CalledProcessError as e:
        raise GitError(
            f"git 명령 실패 (exit={e.returncode}): {' '.join(cmd)}\n{e.stderr}"
        ) from e


def is_git_repo(cwd: Path | None = None) -> bool:
    """현재 디렉토리가 Git 저장소인지 확인."""
    try:
        _run(["git", "rev-parse", "--is-inside-work-tree"], cwd=cwd)
        return True
    except GitError:
        return False


def get_current_branch(cwd: Path | None = None) -> str:
    """현재 브랜치 이름. 초기 커밋 전이거나 detached HEAD도 안전하게 처리."""
    # symbolic-ref 는 초기 커밋 전에도 동작 (HEAD가 refs/heads/X 를 가리키기만 하면 OK)
    try:
        out = _run(["git", "symbolic-ref", "--short", "HEAD"], cwd=cwd)
        return out.strip()
    except GitError:
        pass
    # detached HEAD
    try:
        out = _run(["git", "rev-parse", "--short", "HEAD"], cwd=cwd)
        return f"detached@{out.strip()}"
    except GitError:
        return "(no branch)"

def _parse_status_short(raw: str) -> list[str]:
    """`git status --short` 출력에서 파일 경로만 추출."""
    files: list[str] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        # 형식: "XY path" 또는 "XY old -> new" (rename)
        # 첫 3글자는 status code + space
        path_part = line[3:] if len(line) > 3 else ""
        # rename 처리
        if " -> " in path_part:
            path_part = path_part.split(" -> ", 1)[1]
        path_part = path_part.strip().strip('"')
        if path_part:
            files.append(path_part)
    return files


def collect_changes(cwd: Path | None = None) -> GitChanges:
    """현재 작업 트리의 변경사항 수집.

    수집 범위:
      - git status --short (untracked 포함)
      - git diff HEAD (staged + unstaged, untracked 제외)

    Returns:
        GitChanges: 수집 결과
    Raises:
        GitError: git 명령 실패 또는 git 저장소가 아닌 경우
    """
    if not is_git_repo(cwd):
        raise GitError("현재 디렉토리는 Git 저장소가 아닙니다. (git init 또는 git clone 후 실행)")

    status = _run(["git", "status", "--short"], cwd=cwd)
    # HEAD가 있으면 HEAD와 diff, 없으면(초기 커밋 전) 빈 트리와 diff
    try:
        diff = _run(["git", "diff", "HEAD"], cwd=cwd)
    except GitError:
        # 초기 커밋 전: HEAD 없음 → staged 영역 기준
        diff = _run(["git", "diff", "--cached"], cwd=cwd)

    files = _parse_status_short(status)
    branch = get_current_branch(cwd)

    return GitChanges(
        status=status,
        diff=diff,
        changed_files=files,
        diff_line_count=len(diff.splitlines()),
        branch=branch,
    )

"""git_ops 모듈 테스트 - 실제 임시 git 저장소를 만들어 검증."""
import subprocess
from pathlib import Path

import pytest

from src import git_ops


@pytest.fixture
def empty_repo(tmp_path: Path, monkeypatch) -> Path:
    """초기화만 된 빈 git repo."""
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "t@t.test"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "test"], cwd=tmp_path, check=True)
    return tmp_path


@pytest.fixture
def repo_with_commit(empty_repo: Path) -> Path:
    """초기 커밋이 있는 repo."""
    (empty_repo / "README.md").write_text("# initial\n")
    subprocess.run(["git", "add", "."], cwd=empty_repo, check=True)
    subprocess.run(
        ["git", "commit", "-q", "-m", "init"], cwd=empty_repo, check=True
    )
    return empty_repo


def test_is_git_repo_true(empty_repo: Path):
    assert git_ops.is_git_repo(empty_repo) is True


def test_is_git_repo_false(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert git_ops.is_git_repo(tmp_path) is False


def test_collect_no_changes(repo_with_commit: Path):
    changes = git_ops.collect_changes(repo_with_commit)
    assert changes.is_empty is True
    assert changes.changed_files == []


def test_collect_with_modifications(repo_with_commit: Path):
    # 기존 파일 수정 + 새 파일 추가
    (repo_with_commit / "README.md").write_text("# initial\nadded line\n")
    (repo_with_commit / "new.py").write_text("print('hi')\n")
    subprocess.run(["git", "add", "."], cwd=repo_with_commit, check=True)

    changes = git_ops.collect_changes(repo_with_commit)
    assert changes.is_empty is False
    assert "README.md" in changes.changed_files
    assert "new.py" in changes.changed_files
    assert changes.diff_line_count > 0
    assert "added line" in changes.diff
    assert changes.branch in ("main", "master")


def test_collect_not_git_repo(tmp_path: Path):
    with pytest.raises(git_ops.GitError, match="Git 저장소가 아닙니다"):
        git_ops.collect_changes(tmp_path)


def test_parse_status_short_rename():
    raw = "R  old.py -> new.py\n M file.txt\n?? unknown.txt\n"
    files = git_ops._parse_status_short(raw)
    assert files == ["new.py", "file.txt", "unknown.txt"]


def test_parse_status_short_empty():
    assert git_ops._parse_status_short("") == []
    assert git_ops._parse_status_short("\n\n") == []

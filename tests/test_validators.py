"""validators 모듈 테스트."""
from src import validators


# --- commit -----------------------------------------------------------

def test_parse_commit_with_body():
    raw = "feat: add foo\n\n- change A\n- change B"
    title, body = validators.parse_commit(raw)
    assert title == "feat: add foo"
    assert "- change A" in body
    assert "- change B" in body


def test_parse_commit_title_only():
    title, body = validators.parse_commit("fix: bug")
    assert title == "fix: bug"
    assert body == ""


def test_parse_commit_strips_code_fence():
    raw = "```\nfeat: x\n\n- a\n```"
    title, body = validators.parse_commit(raw)
    assert title == "feat: x"
    assert body == "- a"


def test_validate_commit_ok():
    raw = "feat: 짧은 제목\n\n- 변경 A\n- 변경 B"
    r = validators.validate_commit(raw)
    assert r.ok is True
    assert r.issues == []


def test_validate_commit_empty():
    r = validators.validate_commit("")
    assert r.ok is False
    assert any("비어" in i for i in r.issues)


def test_validate_commit_title_too_long():
    title = "feat: " + "가" * 80
    r = validators.validate_commit(title)
    assert r.ok is False
    assert any("초과" in i for i in r.issues)


def test_validate_commit_warning_over_recommended():
    title = "feat: " + "a" * 50  # 56자 - 권장 50 초과, 최대 72 이내
    r = validators.validate_commit(title)
    assert r.ok is True
    assert any("권장" in w for w in r.warnings)


def test_truncate_commit_title():
    raw = "feat: " + "x" * 100 + "\n\n- body"
    out = validators.truncate_commit_title(raw, hard_max=72)
    title, body = validators.parse_commit(out)
    assert len(title) <= 72
    assert "..." in title
    assert "- body" in body


# --- PR ---------------------------------------------------------------

VALID_PR = """[TITLE]
feat: 새 기능 추가

[BODY]
## Why
- 사용자 요청
- UX 개선

## What
- 모듈 A 추가
- 모듈 B 수정

## How to Test
- pytest 통과 확인
"""


def test_parse_pr_with_markers():
    title, body = validators.parse_pr(VALID_PR)
    assert title == "feat: 새 기능 추가"
    assert "## Why" in body
    assert "## What" in body
    assert "## How to Test" in body


def test_parse_pr_without_markers_fallback():
    raw = "feat: 새 기능\n\n## Why\n- a\n\n## What\n- b\n\n## How to Test\n- c"
    title, body = validators.parse_pr(raw)
    assert title == "feat: 새 기능"
    assert "## Why" in body


def test_validate_pr_ok():
    r = validators.validate_pr(VALID_PR)
    assert r.ok is True, r.issues


def test_validate_pr_missing_section():
    bad = """[TITLE]
feat: x
[BODY]
## Why
- a
## What
- b
"""
    r = validators.validate_pr(bad)
    assert r.ok is False
    assert any("How to Test" in i for i in r.issues)


def test_validate_pr_empty_section():
    bad = """[TITLE]
feat: x
[BODY]
## Why
- a

## What

## How to Test
- c
"""
    r = validators.validate_pr(bad)
    assert r.ok is False
    assert any("## What" in i for i in r.issues)


def test_validate_pr_title_too_long():
    long_title = "feat: " + "가" * 100
    raw = f"[TITLE]\n{long_title}\n[BODY]\n## Why\n- a\n## What\n- b\n## How to Test\n- c"
    r = validators.validate_pr(raw)
    assert r.ok is False
    assert any("80자" in i for i in r.issues)


def test_truncate_pr_title():
    long_title = "feat: " + "x" * 100
    raw = f"[TITLE]\n{long_title}\n[BODY]\n## Why\n- a"
    out = validators.truncate_pr_title(raw, hard_max=80)
    title, _ = validators.parse_pr(out)
    assert len(title) <= 80

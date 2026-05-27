"""커밋 / PR 출력 형식 검증 및 후처리.

검증 실패 시 ValidationIssue를 모아서 반환하고, CLI 단에서 결정한다
(재호출 또는 후처리 — 본 구현은 '경고 출력 + 후처리'로 통일).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


COMMIT_TITLE_MAX = 72
COMMIT_TITLE_RECOMMENDED = 50
PR_TITLE_MAX = 80

REQUIRED_PR_SECTIONS = ("## Why", "## What", "## How to Test")


@dataclass
class ValidationResult:
    ok: bool
    issues: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


# --- 커밋 메시지 -----------------------------------------------------------

def parse_commit(raw: str) -> tuple[str, str]:
    """원본에서 (제목, 본문) 분리. 본문 없으면 빈 문자열."""
    text = raw.strip()
    # AI가 코드블록으로 감싼 경우 제거
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n", "", text)
        text = re.sub(r"\n```\s*$", "", text)
        text = text.strip()
    lines = text.splitlines()
    if not lines:
        return "", ""
    title = lines[0].strip()
    body = "\n".join(lines[1:]).strip()
    # 본문 시작 전 빈 줄 정리
    body = body.lstrip("\n")
    return title, body


def validate_commit(raw: str) -> ValidationResult:
    title, body = parse_commit(raw)
    issues: list[str] = []
    warnings: list[str] = []

    if not title:
        issues.append("커밋 제목이 비어 있습니다.")
    if len(title) > COMMIT_TITLE_MAX:
        issues.append(f"커밋 제목이 {COMMIT_TITLE_MAX}자를 초과합니다 ({len(title)}자).")
    elif len(title) > COMMIT_TITLE_RECOMMENDED:
        warnings.append(
            f"커밋 제목이 권장 {COMMIT_TITLE_RECOMMENDED}자를 초과합니다 ({len(title)}자)."
        )

    if body:
        bullet_lines = [ln for ln in body.splitlines() if ln.strip().startswith("- ")]
        if not bullet_lines:
            warnings.append("본문이 있으나 불릿(`- `)이 없습니다.")

    return ValidationResult(ok=not issues, issues=issues, warnings=warnings)


def truncate_commit_title(raw: str, hard_max: int = COMMIT_TITLE_MAX) -> str:
    """제목이 hard_max를 초과하면 잘라낸다 (후처리)."""
    title, body = parse_commit(raw)
    if len(title) > hard_max:
        title = title[: hard_max - 3].rstrip() + "..."
    if body:
        return f"{title}\n\n{body}"
    return title


# --- PR -------------------------------------------------------------------

PR_TITLE_MARKER = re.compile(r"\[TITLE\]\s*(.+?)\s*\[BODY\]", re.DOTALL)
PR_BODY_MARKER = re.compile(r"\[BODY\]\s*(.+)$", re.DOTALL)


def parse_pr(raw: str) -> tuple[str, str]:
    """[TITLE] / [BODY] 마커로 분리. 마커가 없으면 첫 줄을 제목으로 간주."""
    text = raw.strip()
    title_match = PR_TITLE_MARKER.search(text)
    body_match = PR_BODY_MARKER.search(text)

    if title_match and body_match:
        title = title_match.group(1).strip().splitlines()[0].strip()
        body = body_match.group(1).strip()
        return title, body

    # 폴백: 첫 줄을 제목으로
    lines = text.splitlines()
    if not lines:
        return "", ""
    title = lines[0].strip()
    # "## " 헤더부터 본문 시작으로 간주
    body_start = 1
    for i, ln in enumerate(lines[1:], start=1):
        if ln.strip().startswith("##"):
            body_start = i
            break
    body = "\n".join(lines[body_start:]).strip()
    return title, body


def validate_pr(raw: str) -> ValidationResult:
    title, body = parse_pr(raw)
    issues: list[str] = []
    warnings: list[str] = []

    if not title:
        issues.append("PR 제목이 비어 있습니다.")
    if len(title) > PR_TITLE_MAX:
        issues.append(f"PR 제목이 {PR_TITLE_MAX}자를 초과합니다 ({len(title)}자).")

    for section in REQUIRED_PR_SECTIONS:
        if section not in body:
            issues.append(f"필수 섹션 누락: '{section}'")

    # 각 섹션에 최소 1개 불릿 확인
    if not issues:
        sections = _split_pr_sections(body)
        for header, content in sections.items():
            bullets = [ln for ln in content.splitlines() if ln.strip().startswith("- ")]
            if not bullets:
                issues.append(f"섹션 '{header}'에 불릿이 없습니다 (최소 1개 필요).")

    return ValidationResult(ok=not issues, issues=issues, warnings=warnings)


def _split_pr_sections(body: str) -> dict[str, str]:
    """본문을 ## 헤더 기준으로 분리."""
    sections: dict[str, str] = {}
    current_header: str | None = None
    current_lines: list[str] = []
    for line in body.splitlines():
        if line.strip().startswith("## "):
            if current_header is not None:
                sections[current_header] = "\n".join(current_lines).strip()
            current_header = line.strip()
            current_lines = []
        elif current_header is not None:
            current_lines.append(line)
    if current_header is not None:
        sections[current_header] = "\n".join(current_lines).strip()
    return sections


def truncate_pr_title(raw: str, hard_max: int = PR_TITLE_MAX) -> str:
    """PR 제목이 hard_max 초과 시 잘라낸다."""
    title, body = parse_pr(raw)
    if len(title) > hard_max:
        title = title[: hard_max - 3].rstrip() + "..."
    return f"[TITLE]\n{title}\n[BODY]\n{body}"

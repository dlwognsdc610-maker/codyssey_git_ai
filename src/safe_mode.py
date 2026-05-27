"""Safe mode: 민감정보 마스킹 + diff 전송 범위 제한.

요구사항 (둘 다 구현):
  (A) 특정 패턴(API Key 형태, 이메일 등) 마스킹
  (B) diff 일부만 전송 (최대 파일 수 / 최대 라인 수)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


# --- 마스킹 규칙 ---------------------------------------------------------

# 우선순위: 더 구체적인 패턴 먼저 (general HEX는 마지막)
MASK_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    # Anthropic API key: sk-ant-...
    ("anthropic_key", re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,}"), "[MASKED:ANTHROPIC_KEY]"),
    # OpenAI: sk-...
    ("openai_key", re.compile(r"sk-(?!ant-)[A-Za-z0-9]{20,}"), "[MASKED:OPENAI_KEY]"),
    # GitHub PAT: ghp_, gho_, ghu_, ghs_, ghr_
    ("github_pat", re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"), "[MASKED:GITHUB_TOKEN]"),
    # AWS Access Key ID
    ("aws_akid", re.compile(r"\b(AKIA|ASIA)[A-Z0-9]{16}\b"), "[MASKED:AWS_AKID]"),
    # JWT-like (3개의 base64 세그먼트)
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\b"), "[MASKED:JWT]"),
    # 이메일 주소
    ("email", re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"), "[MASKED:EMAIL]"),
    # Private key 헤더
    ("private_key_header",
     re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
     "[MASKED:PRIVATE_KEY_BLOCK]"),
    # 일반적인 토큰형 (env value 패턴: KEY="long-token")
    ("generic_token_assignment",
     re.compile(r"""(?ix)
        (api[_\-]?key|secret|token|password|passwd|pwd)
        \s*[:=]\s*
        ['"]?([A-Za-z0-9_\-+/=]{16,})['"]?
     """),
     r"\1=[MASKED:SECRET]"),
]


@dataclass
class SafeModeConfig:
    """Safe mode 설정. 비활성 시 enabled=False."""
    enabled: bool = False
    max_files: int = 10
    max_lines: int = 200


@dataclass
class SafeModeReport:
    """마스킹 / 잘라내기 결과 보고."""
    masked_counts: dict[str, int] = field(default_factory=dict)
    files_truncated: bool = False
    lines_truncated: bool = False
    original_line_count: int = 0
    final_line_count: int = 0


def mask_secrets(text: str) -> tuple[str, dict[str, int]]:
    """텍스트에서 민감 패턴을 마스킹한다.

    Returns:
        (masked_text, counts) - counts는 {규칙명: 매칭 수}
    """
    counts: dict[str, int] = {}
    masked = text
    for name, pattern, repl in MASK_PATTERNS:
        masked, n = pattern.subn(repl, masked)
        if n:
            counts[name] = n
    return masked, counts


def _split_diff_by_file(diff: str) -> list[str]:
    """`git diff` 출력을 파일 블록 단위로 분리.

    각 파일 블록은 'diff --git ...' 라인으로 시작한다.
    """
    if not diff.strip():
        return []
    blocks: list[str] = []
    current: list[str] = []
    for line in diff.splitlines(keepends=True):
        if line.startswith("diff --git ") and current:
            blocks.append("".join(current))
            current = [line]
        else:
            current.append(line)
    if current:
        blocks.append("".join(current))
    return blocks


def truncate_diff(diff: str, max_files: int, max_lines: int) -> tuple[str, bool, bool]:
    """diff를 파일 수 / 라인 수 기준으로 잘라낸다.

    Returns:
        (truncated_diff, files_truncated, lines_truncated)
    """
    blocks = _split_diff_by_file(diff)
    files_truncated = False
    if len(blocks) > max_files:
        blocks = blocks[:max_files]
        files_truncated = True

    truncated = "".join(blocks)
    lines = truncated.splitlines(keepends=True)
    lines_truncated = False
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines_truncated = True
        # 마지막에 잘림 표시
        truncated = "".join(lines) + f"\n... [TRUNCATED: {max_lines}줄 제한]\n"
    else:
        truncated = "".join(lines)

    return truncated, files_truncated, lines_truncated


def apply_safe_mode(diff: str, config: SafeModeConfig) -> tuple[str, SafeModeReport]:
    """diff에 safe mode를 적용한다.

    enabled=False면 원본 그대로 반환 + 빈 리포트.
    """
    if not config.enabled:
        return diff, SafeModeReport(
            original_line_count=len(diff.splitlines()),
            final_line_count=len(diff.splitlines()),
        )

    original_lines = len(diff.splitlines())

    # 1) 먼저 잘라내기 (마스킹 비용 절약)
    truncated, files_trunc, lines_trunc = truncate_diff(
        diff, config.max_files, config.max_lines
    )
    # 2) 마스킹
    masked, counts = mask_secrets(truncated)

    return masked, SafeModeReport(
        masked_counts=counts,
        files_truncated=files_trunc,
        lines_truncated=lines_trunc,
        original_line_count=original_lines,
        final_line_count=len(masked.splitlines()),
    )

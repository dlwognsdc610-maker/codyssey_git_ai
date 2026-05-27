#!/usr/bin/env python3
"""AI 기반 Git 커밋 & PR 자동 생성기 - CLI 진입점.

사용:
    python main.py commit [옵션]
    python main.py pr     [옵션]

옵션:
    --model MODEL           모델 ID (기본: claude-haiku-4-5-20251001)
    --temperature FLOAT     0.0~1.0 (기본: 0.3)
    --max-tokens INT        최대 출력 토큰 (기본: 1024)
    --safe-mode             민감정보 마스킹 + diff 크기 제한 활성화
    --max-files INT         safe mode: 최대 파일 수 (기본: 10)
    --max-lines INT         safe mode: 최대 라인 수 (기본: 200)
    --dry-run               API 호출 없이 프롬프트만 출력 (테스트용)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# src 모듈 import 경로 보장
sys.path.insert(0, str(Path(__file__).parent))

from src import ai_client, git_ops, prompts, safe_mode, validators


SEPARATOR = "-" * 60


def _print_info(msg: str) -> None:
    print(f"[INFO] {msg}", file=sys.stderr)


def _print_done(msg: str) -> None:
    print(f"[DONE] {msg}", file=sys.stderr)


def _print_error(msg: str) -> None:
    print(f"[ERROR] {msg}", file=sys.stderr)


def _print_warn(msg: str) -> None:
    print(f"[WARN] {msg}", file=sys.stderr)


def _print_safe_report(report: safe_mode.SafeModeReport) -> None:
    if not report.masked_counts and not report.files_truncated and not report.lines_truncated:
        _print_info("[safe-mode] 마스킹/잘라내기 적용 없음")
        return
    _print_info(
        f"[safe-mode] {report.original_line_count}줄 → {report.final_line_count}줄"
        f"{' (파일 잘림)' if report.files_truncated else ''}"
        f"{' (라인 잘림)' if report.lines_truncated else ''}"
    )
    for name, n in report.masked_counts.items():
        _print_info(f"[safe-mode] 마스킹 '{name}': {n}건")


def _collect_or_exit(args: argparse.Namespace) -> tuple[git_ops.GitChanges, str, safe_mode.SafeModeReport]:
    """git 변경사항 수집 + safe mode 적용. 변경 없으면 종료."""
    try:
        changes = git_ops.collect_changes()
    except git_ops.GitError as e:
        _print_error(str(e))
        sys.exit(2)

    if changes.is_empty:
        _print_info("변경 사항이 없습니다. 종료합니다.")
        sys.exit(0)

    _print_info(f"Git status 수집 완료: {len(changes.changed_files)}개 파일 변경 감지")
    _print_info(f"Git diff 수집 완료: {changes.diff_line_count}줄")

    config = safe_mode.SafeModeConfig(
        enabled=args.safe_mode,
        max_files=args.max_files,
        max_lines=args.max_lines,
    )
    processed_diff, report = safe_mode.apply_safe_mode(changes.diff, config)
    _print_safe_report(report)

    return changes, processed_diff, report


def _call_ai_or_exit(
    *, system: str, user: str, args: argparse.Namespace
) -> ai_client.AICallResult:
    _print_info(f"AI API 요청 중... (model={args.model}, temperature={args.temperature})")
    try:
        result = ai_client.call_anthropic(
            system=system,
            user=user,
            model=args.model,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
        )
    except ai_client.AIClientError as e:
        _print_error(str(e))
        sys.exit(3)
    _print_info(
        f"API 호출 1회 완료 (in={result.input_tokens}tok, out={result.output_tokens}tok, "
        f"stop={result.stop_reason})"
    )
    return result


def cmd_commit(args: argparse.Namespace) -> int:
    changes, diff, _ = _collect_or_exit(args)

    system = prompts.COMMIT_SYSTEM
    user = prompts.build_commit_user_prompt(changes.branch, changes.status, diff)

    if args.dry_run:
        _print_info("--dry-run: API 호출을 건너뜁니다. 프롬프트를 출력합니다.")
        print(SEPARATOR)
        print("[SYSTEM]")
        print(system)
        print(SEPARATOR)
        print("[USER]")
        print(user)
        print(SEPARATOR)
        return 0

    result = _call_ai_or_exit(system=system, user=user, args=args)

    # 검증 + 후처리
    raw = result.text
    validation = validators.validate_commit(raw)
    if not validation.ok:
        for issue in validation.issues:
            _print_warn(f"검증 이슈: {issue}")
        raw = validators.truncate_commit_title(raw)
        _print_info("후처리: 제목 길이 초과 시 자동 잘라내기 적용")
    for w in validation.warnings:
        _print_warn(w)

    _print_done("커밋 메시지 생성 완료")
    print(SEPARATOR)
    print("--- Commit Message ---")
    print(raw)
    print(SEPARATOR)
    return 0


def cmd_pr(args: argparse.Namespace) -> int:
    changes, diff, _ = _collect_or_exit(args)
    _print_info(f"현재 브랜치: {changes.branch}")

    system = prompts.PR_SYSTEM
    user = prompts.build_pr_user_prompt(changes.branch, changes.status, diff)

    if args.dry_run:
        _print_info("--dry-run: API 호출을 건너뜁니다. 프롬프트를 출력합니다.")
        print(SEPARATOR)
        print("[SYSTEM]")
        print(system)
        print(SEPARATOR)
        print("[USER]")
        print(user)
        print(SEPARATOR)
        return 0

    result = _call_ai_or_exit(system=system, user=user, args=args)

    raw = result.text
    validation = validators.validate_pr(raw)
    if not validation.ok:
        for issue in validation.issues:
            _print_warn(f"검증 이슈: {issue}")
        raw = validators.truncate_pr_title(raw)
        _print_info("후처리: PR 제목 길이 초과 시 자동 잘라내기 적용")

    title, body = validators.parse_pr(raw)
    _print_done("PR 초안 생성 완료")
    print(SEPARATOR)
    print("--- PR Title ---")
    print(title)
    print(SEPARATOR)
    print("--- PR Body ---")
    print(body)
    print(SEPARATOR)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-gitgen",
        description="AI 기반 Git 커밋 & PR 자동 생성기",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--model", default=ai_client.DEFAULT_MODEL,
                       help=f"AI 모델 ID (기본: {ai_client.DEFAULT_MODEL})")
        p.add_argument("--temperature", type=float, default=ai_client.DEFAULT_TEMPERATURE,
                       help=f"샘플링 온도 0.0~1.0 (기본: {ai_client.DEFAULT_TEMPERATURE})")
        p.add_argument("--max-tokens", type=int, default=ai_client.DEFAULT_MAX_TOKENS,
                       help=f"최대 출력 토큰 (기본: {ai_client.DEFAULT_MAX_TOKENS})")
        p.add_argument("--safe-mode", action="store_true",
                       help="민감정보 마스킹 + diff 크기 제한 활성화")
        p.add_argument("--max-files", type=int, default=10,
                       help="safe-mode: 최대 파일 수 (기본: 10)")
        p.add_argument("--max-lines", type=int, default=200,
                       help="safe-mode: 최대 diff 라인 수 (기본: 200)")
        p.add_argument("--dry-run", action="store_true",
                       help="API 호출 없이 프롬프트만 출력 (테스트용)")

    p_commit = sub.add_parser("commit", help="커밋 메시지 자동 생성")
    add_common(p_commit)
    p_commit.set_defaults(func=cmd_commit)

    p_pr = sub.add_parser("pr", help="PR 제목/본문 초안 자동 생성")
    add_common(p_pr)
    p_pr.set_defaults(func=cmd_pr)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

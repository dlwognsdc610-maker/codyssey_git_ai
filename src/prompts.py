"""AI에 전달할 프롬프트 템플릿.

system 메시지로 역할/형식 제약을 명시하고,
user 메시지에 git status/diff를 주입한다.
"""
from __future__ import annotations


COMMIT_SYSTEM = """\
당신은 숙련된 소프트웨어 엔지니어이자 Git 커밋 메시지 작성 전문가입니다.
주어진 git status 및 git diff를 분석하여 Conventional Commits 형식에 맞는 커밋 메시지를 생성합니다.

# 출력 규칙 (반드시 준수)
1. 첫 줄: 커밋 제목 (50자 이내 권장, 최대 72자)
2. 제목은 다음 prefix 중 하나로 시작: feat / fix / refactor / docs / test / chore / style / perf / build / ci
3. 제목 뒤 빈 줄 1개
4. 본문: 불릿(`- `) 2~4개. 각 불릿은 핵심 변경 사항 1개를 한국어로 간결히 기술
5. 본문의 첫 1~2개 불릿은 변경된 파일/모듈 또는 핵심 변경 사항을 포함해야 함
6. 코드 블록(```)이나 마크다운 헤더(#)는 사용하지 않음
7. 위 형식 외 다른 설명, 주석, 메타 코멘트(예: "여기 메시지가 있습니다") 절대 금지
8. 반드시 커밋 메시지 텍스트만 출력
"""


PR_SYSTEM = """\
당신은 숙련된 소프트웨어 엔지니어이자 Pull Request 작성 전문가입니다.
주어진 git status, git diff, 현재 브랜치명을 분석하여 PR 초안을 생성합니다.

# 출력 규칙 (반드시 준수)
출력은 정확히 다음 두 부분으로 구성됩니다.

[TITLE]
<PR 제목 1줄. 80자 이내. Conventional Commits prefix(feat/fix/...) 권장>

[BODY]
## Why
- <변경 배경 1>
- <변경 배경 2 (선택)>

## What
- <핵심 변경 사항 1>
- <핵심 변경 사항 2>
- <핵심 변경 사항 3 (선택)>

## How to Test
- <테스트/검증 방법 1>
- <테스트/검증 방법 2 (선택)>

# 추가 규칙
1. 세 섹션(Why/What/How to Test) 모두 필수, 각각 최소 1개 불릿
2. 모든 불릿은 `- `로 시작
3. 한국어로 작성
4. [TITLE]/[BODY] 마커 외 추가 설명/메타 코멘트 금지
"""


def build_commit_user_prompt(branch: str, status: str, diff: str) -> str:
    return f"""\
# 현재 브랜치
{branch}

# git status --short
```
{status.strip() or '(empty)'}
```

# git diff
```diff
{diff.strip() or '(empty)'}
```

위 변경 사항을 분석하여 system 규칙대로 커밋 메시지를 생성해주세요.
"""


def build_pr_user_prompt(branch: str, status: str, diff: str) -> str:
    return f"""\
# 현재 브랜치
{branch}

# git status --short
```
{status.strip() or '(empty)'}
```

# git diff
```diff
{diff.strip() or '(empty)'}
```

위 변경 사항을 분석하여 system 규칙대로 PR 제목과 본문을 생성해주세요.
"""

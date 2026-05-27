# AI 기반 Git 커밋 & PR 자동 생성기 (ai-gitgen)

Git 변경 사항(`git status` + `git diff`)을 분석하여 **Conventional Commits 형식 커밋 메시지**와 **PR 초안**을 자동 생성하는 Python CLI 도구입니다.

- AI 모델: Anthropic Claude Messages API (REST 직접 호출)
- 기본 모델: `claude-haiku-4-5-20251001` (비용/속도 최적)
- 의존성: Python 3.10+, `requests`
- 운영체제: Ubuntu 24.04 LTS / Intel x86 검증

---

## 1. 설치

### 1-1. 시스템 요구사항

```bash
# Ubuntu 24.04 LTS
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git
```

### 1-2. 프로젝트 셋업

```bash
git clone <YOUR_REPO_URL> ai-gitgen
cd ai-gitgen
bash scripts/setup.sh
source .venv/bin/activate
```

### 1-3. 환경변수 설정

```bash
# 일회성
export ANTHROPIC_API_KEY="sk-ant-..."
# 또는 셸 초기화 파일에 영구 등록
echo 'export ANTHROPIC_API_KEY="sk-ant-..."' >> ~/.bashrc
source ~/.bashrc
```

API 키는 https://console.anthropic.com 에서 발급받습니다.

---
-> GEMINI가 무료라 옮김

## 2. 사용법

CLI는 **반드시 Git이 초기화된 프로젝트 루트**에서 실행합니다.

### 2-1. 커밋 메시지 생성

```bash
python /path/to/ai-gitgen/main.py commit
```

### 2-2. PR 초안 생성

```bash
python /path/to/ai-gitgen/main.py pr
```

### 2-3. CLI 옵션

| 옵션 | 기본값 | 설명 |
|---|---|---|
| `--model` | `claude-haiku-4-5-20251001` | Anthropic 모델 ID |
| `--temperature` | `0.3` | 샘플링 온도 (0.0 = 결정적, 1.0 = 다양) |
| `--max-tokens` | `1024` | 출력 최대 토큰 |
| `--safe-mode` | off | 민감정보 마스킹 + diff 크기 제한 활성화 |
| `--max-files` | `10` | safe-mode: 최대 파일 수 |
| `--max-lines` | `200` | safe-mode: 최대 diff 라인 수 |
| `--dry-run` | off | API 호출 없이 프롬프트만 출력 (디버깅용) |

### 2-4. 파라미터 가이드

- **`temperature`**
  - `0.0~0.3`: 결정적이고 안정적인 출력. 커밋/PR 같은 형식 고정 작업에 권장.
  - `0.5~0.7`: 표현이 다양해짐. 본 도구에는 비권장.
- **`max_tokens`**
  - 커밋 메시지는 `512`도 충분, PR은 `1024` 권장.
  - 출력 잘림 발생 시 늘립니다 (단, 비용 증가).
- **`--safe-mode`**
  - diff에 API 키/이메일/JWT 등이 섞일 가능성 있는 환경에서 항상 켭니다.
  - 큰 변경(파일 100개 등) 시에도 자동 잘라내기로 토큰 비용을 통제합니다.

---

## 3. 출력 예시

### 3-1. 커밋 메시지 생성

```
$ python main.py commit
[INFO] Git status 수집 완료: 3개 파일 변경 감지
[INFO] Git diff 수집 완료: 128줄
[INFO] [safe-mode] 마스킹/잘라내기 적용 없음
[INFO] AI API 요청 중... (model=claude-haiku-4-5-20251001, temperature=0.3)
[INFO] API 호출 1회 완료 (in=842tok, out=87tok, stop=end_turn)
[DONE] 커밋 메시지 생성 완료
------------------------------------------------------------
--- Commit Message ---
feat: Git 변경 사항 기반 커밋 메시지 자동 생성 기능 추가

- git diff 결과를 수집해 AI 입력 컨텍스트로 전달하도록 구현
- 커밋 메시지 템플릿(feat/fix 등) 생성 규칙 적용
- API Key 미설정 시 안내 메시지 및 에러 처리 개선
------------------------------------------------------------
```

### 3-2. PR 초안 생성

```
$ python main.py pr
[INFO] Git status 수집 완료: 5개 파일 변경 감지
[INFO] Git diff 수집 완료: 234줄
[INFO] 현재 브랜치: feature/commit-pr-generator
[INFO] AI API 요청 중... (model=claude-haiku-4-5-20251001, temperature=0.3)
[INFO] API 호출 1회 완료 (in=1502tok, out=294tok, stop=end_turn)
[DONE] PR 초안 생성 완료
------------------------------------------------------------
--- PR Title ---
feat: 커밋/PR 자동 생성 기능 추가
------------------------------------------------------------
--- PR Body ---
## Why
- 팀 협업 시 커밋 메시지와 PR 설명 작성에 시간이 소요되어 자동 생성 도구가 필요했습니다.
- Git 변경 사항을 기반으로 일관된 형식의 요약 텍스트를 생성해 리뷰 효율을 높이고자 했습니다.

## What
- git status, git diff 결과를 수집해 AI 입력 컨텍스트로 전달하는 로직 추가
- 커밋 메시지 자동 생성 기능(python main.py commit) 구현
- PR 제목/본문 자동 생성 기능(python main.py pr) 및 템플릿 적용
- API Key 누락/요청 실패 시 에러 메시지 및 예외 처리 개선

## How to Test
- 환경변수 설정: export ANTHROPIC_API_KEY="YOUR_KEY"
- 커밋 메시지 생성: python main.py commit
- PR 초안 생성: python main.py pr
- 결과로 출력된 PR 본문이 Why/What/How to Test 구조와 길이 규칙을 만족하는지 확인
------------------------------------------------------------
```

### 3-3. API Key 미설정

```
$ python main.py commit
[INFO] Git status 수집 완료: 1개 파일 변경 감지
[INFO] Git diff 수집 완료: 12줄
[INFO] AI API 요청 중... (model=claude-haiku-4-5-20251001, temperature=0.3)
[ERROR] ANTHROPIC_API_KEY 환경변수가 설정되지 않았습니다.
예) export ANTHROPIC_API_KEY="sk-ant-..."
```

### 3-4. 변경 사항 없음

```
$ python main.py commit
[INFO] 변경 사항이 없습니다. 종료합니다.
```

### 3-5. Safe mode 동작

```
$ python main.py commit --safe-mode
[INFO] Git status 수집 완료: 2개 파일 변경 감지
[INFO] Git diff 수집 완료: 458줄
[INFO] [safe-mode] 458줄 → 200줄 (라인 잘림)
[INFO] [safe-mode] 마스킹 'anthropic_key': 1건
[INFO] [safe-mode] 마스킹 'email': 2건
[INFO] AI API 요청 중...
...
```

---

## 4. 주의사항 / 운영 가이드

### 4-1. 민감정보 보호

본 도구는 `git diff` 내용을 외부 AI API에 전송합니다. 다음 항목이 diff에 포함될 수 있으므로 주의하십시오:

- API Key, 토큰 (Anthropic, OpenAI, GitHub PAT, AWS, JWT 등)
- 비밀번호, private key 블록
- 이메일 주소, 개인정보

→ **`--safe-mode` 옵션을 항상 활성화**하여 다음 보호를 적용합니다:

| 보호 항목 | 정규표현식 패턴 | 마스킹 |
|---|---|---|
| Anthropic key | `sk-ant-[...]` | `[MASKED:ANTHROPIC_KEY]` |
| OpenAI key | `sk-[...]` | `[MASKED:OPENAI_KEY]` |
| GitHub PAT | `gh[pousr]_[...]` | `[MASKED:GITHUB_TOKEN]` |
| AWS Access Key ID | `AKIA[...]` / `ASIA[...]` | `[MASKED:AWS_AKID]` |
| JWT | `eyJ[...]\.[...]\.[...]` | `[MASKED:JWT]` |
| Private key 블록 | `-----BEGIN ... PRIVATE KEY-----` | `[MASKED:PRIVATE_KEY_BLOCK]` |
| 이메일 | RFC-light 패턴 | `[MASKED:EMAIL]` |
| 일반 토큰 할당 | `(api_key\|secret\|token\|password)=...` | `KEY=[MASKED:SECRET]` |

또한 `--safe-mode`는 diff 크기를 제한합니다 (기본: 최대 10개 파일, 최대 200줄).

### 4-2. 비용 및 요청 횟수

- 기본적으로 **1회 실행당 API 호출 1회**입니다 (커밋 1회, PR 1회).
- 호출마다 입력/출력 토큰 수가 stderr에 기록됩니다.
- Claude Haiku 4.5 단가는 입력 $1/1M, 출력 $5/1M (참조 시점 기준 · 변동 가능). 1회 호출 비용은 보통 $0.001 미만입니다.
- 큰 diff(수천 줄)를 그대로 보내면 비용이 빠르게 증가하므로 `--safe-mode` 또는 `git add -p`로 변경 범위를 좁히는 것을 권장합니다.

### 4-3. 생성 결과는 최종 정답이 아닙니다

AI 출력은 출발점입니다. 다음을 직접 검토 후 사용하십시오:

- 변경 의도가 정확히 표현됐는지
- prefix(`feat`/`fix`/`refactor`)가 적절한지
- 본문/섹션 불릿이 변경 사항을 누락하지 않았는지

---

## 5. 개발 / 테스트

```bash
# 단위 테스트 (네트워크 호출 없음)
bash scripts/run_tests.sh

# 특정 테스트만
bash scripts/run_tests.sh tests/test_safe_mode.py -v
```

테스트는 다음을 검증합니다:

- `git_ops`: 실제 임시 git 저장소로 status/diff 수집 동작
- `safe_mode`: 모든 마스킹 규칙 + 잘라내기
- `validators`: 커밋/PR 형식 파싱 및 검증, 후처리
- `ai_client`: `requests` 모킹으로 HTTP 상태 분기 (200/401/429/500/timeout/connection error)
- `test_cli_integration`: `main.py`를 서브프로세스로 실행하여 `--dry-run`, safe-mode, 에러 분기 검증

---

## 6. 프로젝트 구조

```
ai-gitgen/
├── main.py                      # CLI 진입점 (argparse)
├── src/
│   ├── git_ops.py               # git status/diff 수집
│   ├── ai_client.py             # Anthropic REST 클라이언트
│   ├── prompts.py               # 시스템/유저 프롬프트 템플릿
│   ├── safe_mode.py             # 민감정보 마스킹 + diff 잘라내기
│   └── validators.py            # 출력 형식 검증/후처리
├── tests/
│   ├── test_git_ops.py
│   ├── test_safe_mode.py
│   ├── test_validators.py
│   ├── test_ai_client.py
│   └── test_cli_integration.py
├── scripts/
│   ├── setup.sh                 # Ubuntu 24.04 환경 셋업
│   └── run_tests.sh
├── requirements.txt             # 런타임 의존성 (requests)
├── requirements-dev.txt         # 개발/테스트 (+ pytest)
├── .env.example
└── README.md
```

---

## 7. 라이선스 / 면책

본 도구가 생성하는 모든 커밋/PR 문구는 초안이며, 최종 검토 책임은 사용자에게 있습니다.

"""Google Gemini API REST 클라이언트.

학습 목적상 SDK 대신 requests를 직접 사용하여 REST 호출 흐름을 명시한다.
endpoint: https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass

import requests


API_URL_TEMPLATE = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)
DEFAULT_MODEL = "gemini-2.5-flash"
DEFAULT_TEMPERATURE = 0.3
DEFAULT_MAX_TOKENS = 1024
DEFAULT_TIMEOUT_SEC = 60


class AIClientError(Exception):
    """AI 호출 관련 예외 (인증, 네트워크, 응답 형식 등 통합)."""


@dataclass
class AICallResult:
    """API 호출 결과 (provider 무관 추상화)."""
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    stop_reason: str


def get_api_key() -> str:
    """환경변수에서 API 키 읽기. 없으면 예외.

    `GEMINI_API_KEY` 가 우선, 없으면 `GOOGLE_API_KEY` 도 허용 (Google 관례).
    """
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        raise AIClientError(
            "GEMINI_API_KEY 환경변수가 설정되지 않았습니다.\n"
            'Google AI Studio에서 발급 후 다음과 같이 설정:\n'
            '  export GEMINI_API_KEY="..."'
        )
    return key


def call_llm(
    *,
    system: str,
    user: str,
    model: str = DEFAULT_MODEL,
    temperature: float = DEFAULT_TEMPERATURE,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    timeout: int = DEFAULT_TIMEOUT_SEC,
    api_key: str | None = None,
) -> AICallResult:
    """Gemini generateContent API 호출.

    Args:
        system: 시스템 프롬프트 (systemInstruction 으로 전달)
        user:   유저 프롬프트 (contents 의 user role 메시지)
        model:  모델 ID (예: gemini-2.5-flash, gemini-3.5-flash)
        temperature:  0.0 ~ 2.0 (Gemini 범위. 본 도구는 0.0~1.0 권장)
        max_tokens:   최대 출력 토큰 (maxOutputTokens 로 전달)
        timeout:      네트워크 타임아웃(초)
        api_key:      명시적 키. None이면 환경변수에서 읽음.

    Raises:
        AIClientError: 인증 실패, 네트워크 오류, 응답 형식 오류 등
    """
    key = api_key or get_api_key()
    url = API_URL_TEMPLATE.format(model=model)

    headers = {
        "x-goog-api-key": key,
        "Content-Type": "application/json",
    }
    payload = {
        "contents": [
            {"role": "user", "parts": [{"text": user}]}
        ],
        "systemInstruction": {
            "parts": [{"text": system}]
        },
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
    }

    # --- HTTP 전송 ---------------------------------------------------------
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
    except requests.Timeout as e:
        raise AIClientError(f"API 호출 타임아웃 ({timeout}초 초과): {e}") from e
    except requests.ConnectionError as e:
        raise AIClientError(f"네트워크 연결 실패: {e}") from e
    except requests.RequestException as e:
        raise AIClientError(f"요청 실패: {e}") from e

    # --- HTTP status 분기 (errno 같은 의미) -------------------------------
    if resp.status_code in (401, 403):
        # Gemini는 401(invalid auth) / 403(permission denied) 둘 다 키 문제
        raise AIClientError(
            f"인증 실패 (HTTP {resp.status_code}): GEMINI_API_KEY가 잘못되었거나 "
            "권한이 없습니다. Google AI Studio에서 키 상태를 확인하세요."
        )
    if resp.status_code == 429:
        raise AIClientError(
            "Rate limit 초과 (HTTP 429): 잠시 후 다시 시도하거나 요청 빈도를 낮춰주세요."
        )
    if resp.status_code >= 400:
        # 응답 본문에서 오류 메시지 추출 시도
        try:
            err = resp.json()
            msg = err.get("error", {}).get("message", resp.text)
        except (json.JSONDecodeError, ValueError):
            msg = resp.text
        raise AIClientError(f"API 오류 (HTTP {resp.status_code}): {msg}")

    # --- 응답 파싱 ---------------------------------------------------------
    try:
        data = resp.json()
    except (json.JSONDecodeError, ValueError) as e:
        raise AIClientError(
            f"응답 JSON 파싱 실패: {e}\n원본: {resp.text[:500]}"
        ) from e

    # Gemini 응답 구조:
    #   {
    #     "candidates": [
    #       {
    #         "content": {"parts": [{"text": "..."}], "role": "model"},
    #         "finishReason": "STOP"
    #       }
    #     ],
    #     "usageMetadata": {"promptTokenCount": N, "candidatesTokenCount": M, ...}
    #   }
    candidates = data.get("candidates", [])
    if not candidates:
        # safetyRatings 차단 등으로 candidates 가 비는 경우
        prompt_feedback = data.get("promptFeedback", {})
        raise AIClientError(
            f"응답에 candidates 가 없습니다. "
            f"promptFeedback: {prompt_feedback}, 원본: {data}"
        )

    first = candidates[0]
    content = first.get("content", {})
    parts = content.get("parts", [])
    text_parts = [
        part.get("text", "")
        for part in parts
        if isinstance(part, dict) and "text" in part
    ]
    if not text_parts:
        raise AIClientError(
            f"응답에서 텍스트 part를 찾을 수 없습니다. 원본 응답: {data}"
        )

    usage = data.get("usageMetadata", {})
    return AICallResult(
        text="".join(text_parts).strip(),
        model=data.get("modelVersion", model),
        input_tokens=usage.get("promptTokenCount", 0),
        output_tokens=usage.get("candidatesTokenCount", 0),
        stop_reason=first.get("finishReason", "unknown"),
    )

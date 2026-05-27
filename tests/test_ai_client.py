"""ai_client 모듈 테스트 - requests를 모킹하여 네트워크 없이 검증."""
from unittest.mock import patch, MagicMock

import pytest
import requests

from src import ai_client


def _mock_response(status_code=200, json_data=None, text=""):
    m = MagicMock()
    m.status_code = status_code
    m.json.return_value = json_data or {}
    m.text = text
    return m


# --- get_api_key -----------------------------------------------------

def test_get_api_key_present(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    assert ai_client.get_api_key() == "sk-ant-test"


def test_get_api_key_missing(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(ai_client.AIClientError, match="ANTHROPIC_API_KEY"):
        ai_client.get_api_key()


# --- call_anthropic - 성공 경로 -------------------------------------

def test_call_anthropic_success():
    fake_response = _mock_response(
        status_code=200,
        json_data={
            "content": [{"type": "text", "text": "Hello result"}],
            "model": "claude-haiku-4-5-20251001",
            "usage": {"input_tokens": 10, "output_tokens": 20},
            "stop_reason": "end_turn",
        },
    )
    with patch.object(requests, "post", return_value=fake_response) as mock_post:
        result = ai_client.call_anthropic(
            system="sys",
            user="usr",
            api_key="sk-ant-fake",
        )
    assert result.text == "Hello result"
    assert result.input_tokens == 10
    assert result.output_tokens == 20
    assert result.stop_reason == "end_turn"

    # 호출 인자 검증
    call_kwargs = mock_post.call_args.kwargs
    assert call_kwargs["headers"]["x-api-key"] == "sk-ant-fake"
    assert call_kwargs["headers"]["anthropic-version"] == ai_client.API_VERSION
    payload = call_kwargs["json"]
    assert payload["model"] == ai_client.DEFAULT_MODEL
    assert payload["system"] == "sys"
    assert payload["messages"] == [{"role": "user", "content": "usr"}]


def test_call_anthropic_concatenates_multiple_text_blocks():
    fake_response = _mock_response(
        status_code=200,
        json_data={
            "content": [
                {"type": "text", "text": "part1 "},
                {"type": "text", "text": "part2"},
            ],
            "model": "x",
            "usage": {"input_tokens": 1, "output_tokens": 1},
            "stop_reason": "end_turn",
        },
    )
    with patch.object(requests, "post", return_value=fake_response):
        result = ai_client.call_anthropic(system="s", user="u", api_key="k")
    assert result.text == "part1 part2"


# --- call_anthropic - 오류 경로 -------------------------------------

def test_call_anthropic_401():
    fake = _mock_response(status_code=401, json_data={"error": {"message": "bad key"}})
    with patch.object(requests, "post", return_value=fake):
        with pytest.raises(ai_client.AIClientError, match="인증 실패"):
            ai_client.call_anthropic(system="s", user="u", api_key="k")


def test_call_anthropic_429():
    fake = _mock_response(status_code=429)
    with patch.object(requests, "post", return_value=fake):
        with pytest.raises(ai_client.AIClientError, match="Rate limit"):
            ai_client.call_anthropic(system="s", user="u", api_key="k")


def test_call_anthropic_500_with_message():
    fake = _mock_response(
        status_code=500,
        json_data={"error": {"message": "internal boom"}},
    )
    with patch.object(requests, "post", return_value=fake):
        with pytest.raises(ai_client.AIClientError, match="internal boom"):
            ai_client.call_anthropic(system="s", user="u", api_key="k")


def test_call_anthropic_timeout():
    with patch.object(requests, "post", side_effect=requests.Timeout("timed out")):
        with pytest.raises(ai_client.AIClientError, match="타임아웃"):
            ai_client.call_anthropic(system="s", user="u", api_key="k")


def test_call_anthropic_connection_error():
    with patch.object(requests, "post", side_effect=requests.ConnectionError("dns")):
        with pytest.raises(ai_client.AIClientError, match="네트워크"):
            ai_client.call_anthropic(system="s", user="u", api_key="k")


def test_call_anthropic_empty_content():
    fake = _mock_response(
        status_code=200,
        json_data={"content": [], "model": "x", "usage": {}, "stop_reason": "end_turn"},
    )
    with patch.object(requests, "post", return_value=fake):
        with pytest.raises(ai_client.AIClientError, match="텍스트 블록"):
            ai_client.call_anthropic(system="s", user="u", api_key="k")

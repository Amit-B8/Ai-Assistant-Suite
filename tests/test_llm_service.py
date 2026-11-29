import json
import pytest
import requests
from src.config import Settings
from src.services.llm_service import LLMError, LLMService, parse_json_response


@pytest.mark.parametrize("provider", ["ollama", "openai_compatible"])
def test_standard_response_and_request(http, provider):
    post, response = http
    llm = LLMService(Settings(provider=provider, api_key="test-key"))
    response.json.return_value = ({"response": "Hello"} if provider == "ollama" else
                                  {"choices": [{"message": {"content": "Hello"}}]})
    assert llm.generate("Hi") == "Hello"
    kwargs = post.call_args.kwargs
    assert kwargs["timeout"] == (10, 120)
    assert kwargs["json"]["stream"] is False
    if provider == "ollama":
        assert post.call_args.args[0].endswith("/api/generate")
        assert "Authorization" not in kwargs["headers"]
    else:
        assert post.call_args.args[0].endswith("/chat/completions")
        assert kwargs["headers"]["Authorization"] == "Bearer test-key"
    response.__exit__.assert_called_once()


@pytest.mark.parametrize("provider", ["ollama", "openai_compatible"])
def test_json_mode(http, provider):
    post, response = http
    response.json.return_value = ({"response": '{"ok": true}'} if provider == "ollama" else
        {"choices": [{"message": {"content": '{"ok": true}'}}]})
    assert LLMService(Settings(provider=provider, api_key="key")).generate_json("Return JSON") == {"ok": True}
    payload = post.call_args.kwargs["json"]
    assert payload.get("format") == "json" if provider == "ollama" else payload["response_format"] == {"type": "json_object"}


@pytest.mark.parametrize("raw", ['{"ok": true}', '```json\n{"ok": true}\n```', '```\n{"ok": true}\n```'])
def test_parse_json_fences(raw):
    assert parse_json_response(raw) == {"ok": True}


def test_invalid_json():
    with pytest.raises(LLMError, match="invalid JSON"):
        parse_json_response("bad")


@pytest.mark.parametrize("error, message", [(requests.Timeout(), "timed out"),
    (requests.ConnectionError(), "Cannot reach")])
def test_transport_errors(http, error, message):
    post, _ = http
    post.side_effect = error
    with pytest.raises(LLMError, match=message):
        LLMService(Settings()).generate("Hi")


def test_http_error_closes_response_and_hides_secrets(http):
    _, response = http
    error = requests.HTTPError("secret-key-in-url", response=response)
    response.status_code = 401
    response.raise_for_status.side_effect = error
    with pytest.raises(LLMError, match="HTTP 401") as caught:
        LLMService(Settings()).generate("Hi")
    assert "secret-key" not in str(caught.value)
    response.close.assert_called_once()


@pytest.mark.parametrize("data", [[], {}, {"response": ""}, {"response": None}, {"error": "bad"}])
def test_malformed_response(http, data):
    http[1].json.return_value = data
    with pytest.raises(LLMError):
        LLMService(Settings()).generate("Hi")


def test_missing_cloud_key_never_sends_request(http):
    with pytest.raises(LLMError, match="LLM_API_KEY"):
        LLMService(Settings(provider="openai_compatible")).generate("Hi")
    http[0].assert_not_called()


@pytest.mark.parametrize("provider", ["ollama", "openai_compatible"])
def test_streaming(http, provider):
    if provider == "ollama":
        lines = [json.dumps({"response": "Hi", "done": False}),
                 json.dumps({"response": "!", "done": True})]
    else:
        lines = [": heartbeat", "", 'data: {"choices":[{"delta":{"role":"assistant"}}]}',
            'data: {"choices":[{"delta":{"content":"Hi"}}]}',
            'data: {"choices":[{"delta":{"content":"!"},"finish_reason":"stop"}]}', "data: [DONE]"]
    http[1].iter_lines.return_value = iter(lines)
    llm = LLMService(Settings(provider=provider, api_key="key"))
    assert "".join(llm.stream("Hi")) == "Hi!"
    assert http[0].call_args.kwargs["stream"] is True
    http[1].__exit__.assert_called_once()


@pytest.mark.parametrize("lines", [[], ['{"response":"partial"}'], ["not-json"], ["[]"], ['{"error":"failed"}']])
def test_broken_stream(http, lines):
    http[1].iter_lines.return_value = iter(lines)
    with pytest.raises(LLMError):
        list(LLMService(Settings()).stream("Hi"))

"""HTTP adapter for Ollama and OpenAI-compatible chat APIs."""
import json
import re
from dataclasses import replace
from typing import Iterator
import requests
from src.config import Settings
from src.services.chunking_service import Chunk
from src.services.demo_service import DemoRequest, generate_demo


class LLMError(RuntimeError):
    """A provider failed or returned unusable output."""


def parse_json_response(raw: str):
    """Accept strict JSON or a single markdown-fenced JSON value."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE)
    try:
        return json.loads(cleaned)
    except (ValueError, TypeError) as exc:
        raise LLMError("The model returned invalid JSON. Try generating again.") from exc


class LLMService:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings.from_env()

    def _request(self, prompt, stream=False, json_mode=False):
        config = self.settings
        payload = {"model": config.model, "stream": stream}
        headers = {"Content-Type": "application/json"}
        if config.provider == "ollama":
            url = f"{config.base_url.rstrip('/')}/api/generate"
            payload["prompt"] = prompt
            if json_mode:
                payload["format"] = "json"
        else:
            if not config.api_key:
                raise LLMError("Set LLM_API_KEY for your OpenAI-compatible provider.")
            url = f"{config.base_url.rstrip('/')}/chat/completions"
            headers["Authorization"] = f"Bearer {config.api_key}"
            payload["messages"] = [{"role": "user", "content": prompt}]
            if json_mode:
                payload["response_format"] = {"type": "json_object"}
        response = requests.post(url, json=payload, headers=headers,
                                 timeout=(10, config.timeout), stream=stream)
        try:
            response.raise_for_status()
        except requests.RequestException:
            response.close()
            raise
        return response

    def _error(self, exc):
        if isinstance(exc, requests.Timeout):
            return LLMError("The model request timed out. Try again or increase LLM_TIMEOUT.")
        if isinstance(exc, requests.HTTPError):
            status = getattr(exc.response, "status_code", "unknown")
            return LLMError(f"The LLM provider returned HTTP {status}. Check model, URL, and credentials.")
        if isinstance(exc, requests.RequestException):
            return LLMError("Cannot reach the LLM provider. Check its URL and that it is running.")
        return LLMError("The LLM provider returned a malformed or empty response.")

    def generate(self, prompt: str, *, json_mode=False, demo_request: DemoRequest | None = None) -> str:
        if self.settings.provider == "demo":
            try:
                result = generate_demo(demo_request or DemoRequest("summary", [Chunk(prompt, ())]))
                return json.dumps(result, ensure_ascii=False) if json_mode or not isinstance(result, str) else result
            except ValueError as exc:
                raise LLMError(str(exc)) from exc
        try:
            with self._request(prompt, json_mode=json_mode) as response:
                data = response.json()
                if not isinstance(data, dict):
                    raise ValueError("Expected an object")
                if "error" in data:
                    raise LLMError("The LLM provider reported a generation error.")
                result = (data["response"] if self.settings.provider == "ollama"
                          else data["choices"][0]["message"]["content"])
                if not isinstance(result, str) or not result.strip():
                    raise ValueError("Empty content")
                return result
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as exc:
            raise self._error(exc) from exc

    def stream(self, prompt: str, *, demo_request: DemoRequest | None = None) -> Iterator[str]:
        """Yield NDJSON (Ollama) or SSE (chat completions) content safely."""
        if self.settings.provider == "demo":
            result = self.generate(prompt, demo_request=demo_request)
            for start in range(0, len(result), 40):
                yield result[start:start + 40]
            return
        try:
            with self._request(prompt, stream=True) as response:
                received = finished = False
                for line in response.iter_lines(decode_unicode=True):
                    if isinstance(line, bytes):
                        line = line.decode("utf-8")
                    if not line or line.startswith(":"):
                        continue
                    if self.settings.provider == "openai_compatible":
                        if not line.startswith("data:"):
                            continue
                        line = line[5:].strip()
                        if line == "[DONE]":
                            finished = True
                            break
                    data = json.loads(line)
                    if not isinstance(data, dict):
                        raise ValueError("Expected a stream object")
                    if "error" in data:
                        raise LLMError("The LLM provider reported a streaming error.")
                    if self.settings.provider == "ollama":
                        content = data.get("response", "")
                        finished = bool(data.get("done"))
                    else:
                        choices = data.get("choices", [])
                        content = (choices[0].get("delta", {}).get("content") or "") if choices else ""
                        if choices and choices[0].get("finish_reason"):
                            finished = True
                    if not isinstance(content, str):
                        raise ValueError("Invalid stream content")
                    if content:
                        received = True
                        yield content
                if not received or not finished:
                    raise LLMError("The model stream was empty or interrupted. Try again.")
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as exc:
            raise self._error(exc) from exc

    def generate_json(self, prompt: str, *, demo_request: DemoRequest | None = None):
        if self.settings.provider == "demo":
            return parse_json_response(self.generate(prompt, json_mode=True, demo_request=demo_request))
        return parse_json_response(self.generate(prompt +
            "\nReturn only a valid JSON object, without markdown or commentary.", json_mode=True))


def generate_response(prompt: str, model: str | None = None):
    """Compatibility helper for the existing coaching and CLI modules."""
    settings = Settings.from_env()
    return LLMService(replace(settings, model=model) if model else settings).generate(prompt)

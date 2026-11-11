import time
from urllib.parse import urlparse

import httpx
from pydantic import TypeAdapter

from agent.config import PROMPT_VERSION, Settings
from agent.models import FinalAction, ToolAction

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class ModelError(RuntimeError):
    pass


class OpenAICompatModel:
    """Gọi bất kỳ API tương thích OpenAI (/chat/completions): UIT, OpenAI, Gemini, Groq,
    OpenRouter, Ollama... Đổi provider chỉ cần sửa .env, không sửa code."""

    def __init__(self, settings: Settings):
        self.settings = settings
        parsed = urlparse(settings.base_url)
        local = parsed.hostname in LOCAL_HOSTS
        if not parsed.hostname or not (parsed.scheme == "https" or (local and parsed.scheme == "http")):
            raise ValueError(
                "OPENAI_BASE_URL phải là HTTPS (hoặc http://localhost cho model chạy local)."
            )

    def _payload(self, messages: list[dict], schema: dict | None = None,
                 max_tokens: int | None = None) -> dict:
        s = self.settings
        payload = {"model": s.model, "messages": messages, "stream": False}
        payload[s.token_param] = max_tokens or s.max_tokens
        if s.temperature is not None:
            payload["temperature"] = s.temperature
        if s.send_tool_choice:
            payload["tool_choice"] = "none"
        if s.response_format == "json_schema":
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "custom_output" if schema else "agent_action",
                    "schema": schema or TypeAdapter(ToolAction | FinalAction).json_schema(),
                },
            }
        elif s.response_format == "json_object":
            payload["response_format"] = {"type": "json_object"}
        # "none": không gửi response_format; prompt đã yêu cầu JSON, parse_action tự bóc ```json.
        return payload

    def complete(self, messages: list[dict], trace, schema: dict | None = None,
                 prompt_version: str = PROMPT_VERSION, max_tokens: int | None = None) -> str:
        settings = self.settings
        max_tokens = max_tokens or settings.max_tokens
        trace.emit("model_started", model=settings.model, prompt_version=prompt_version,
                   max_tokens=max_tokens)
        started = time.perf_counter()
        try:
            with httpx.Client(
                proxy=settings.proxy, timeout=settings.timeout,
                follow_redirects=False, trust_env=False,
            ) as client:
                response = client.post(
                    settings.base_url + "/chat/completions",
                    headers={"Authorization": f"Bearer {settings.api_key}"},
                    json=self._payload(messages, schema, max_tokens),
                )
                if response.status_code != 200:
                    raise ModelError(
                        f"Model API trả HTTP {response.status_code}. "
                        "Kiểm tra key, OPENAI_BASE_URL, MODEL_NAME, RESPONSE_FORMAT. "
                        f"Chi tiết: {response.text[:200]}"
                    )
                data = response.json()
            choice = data["choices"][0]
            if choice.get("finish_reason") == "length":
                raise ModelError("Model hết giới hạn token; thử tăng MODEL_MAX_TOKENS.")
            content = choice["message"].get("content")
            if not isinstance(content, str) or not content.strip():
                raise ModelError("Model API trả nội dung trống.")
            usage = data.get("usage") or {}
            cost = None
            if settings.input_price is not None and settings.output_price is not None:
                if "prompt_tokens" in usage and "completion_tokens" in usage:
                    cost = (
                        usage["prompt_tokens"] * settings.input_price
                        + usage["completion_tokens"] * settings.output_price
                    ) / 1_000_000
            trace.emit(
                "model_completed", model=settings.model,
                duration_ms=round((time.perf_counter() - started) * 1000),
                prompt_tokens=usage.get("prompt_tokens"),
                completion_tokens=usage.get("completion_tokens"),
                cost_usd=cost,
            )
            return content
        except (httpx.HTTPError, KeyError, IndexError, ValueError, ModelError) as exc:
            trace.emit("model_error", error_type=type(exc).__name__)
            if isinstance(exc, ModelError):
                raise
            raise ModelError(
                "Không gọi được model API. Kiểm tra kết nối/proxy rồi bấm thử lại; bài đã lưu."
            ) from None


# Giữ tên cũ để api/server.py, evals/*.py không phải sửa.
UITModel = OpenAICompatModel
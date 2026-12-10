import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
PROMPT_VERSION = "speaking-v2.1"
DISCLAIMER = "Điểm ước lượng do AI chấm, chỉ dùng để luyện tập, không thay thế điểm thi chính thức."
TEXT_LIMITATION = (
    "Đánh giá từ text chỉ phản ánh diễn đạt, từ vựng và ngữ pháp. "
    "Không quan sát được tốc độ nói, ngập ngừng thực tế hoặc phát âm."
)


@dataclass(frozen=True)
class Settings:
    api_key: str = field(repr=False)
    base_url: str = "https://llm.uit.edu.vn/gemma/v1"
    model: str = "gemma-4-26b"
    proxy: str | None = None
    timeout: float = 90
    max_tokens: int = 3000
    response_format: str = "json_schema"  # json_schema | json_object | none
    token_param: str = "max_tokens"  # hoặc max_completion_tokens (OpenAI model mới)
    temperature: float | None = 0
    send_tool_choice: bool = False
    input_price: float | None = None
    output_price: float | None = None

    @classmethod
    def load(cls):
        load_dotenv(ROOT / ".env")
        key = os.getenv("OPENAI_API_KEY", "")
        if not key:
            raise ValueError("Thiếu OPENAI_API_KEY trong .env của dự án.")
        fmt = os.getenv("RESPONSE_FORMAT", "json_schema").strip().lower()
        if fmt not in {"json_schema", "json_object", "none"}:
            raise ValueError("RESPONSE_FORMAT phải là json_schema, json_object hoặc none.")
        return cls(
            api_key=key,
            base_url=os.getenv("OPENAI_BASE_URL", cls.base_url).rstrip("/"),
            model=os.getenv("MODEL_NAME", cls.model),
            proxy=os.getenv("MODEL_PROXY") or os.getenv("UIT_PROXY") or None,
            timeout=float(os.getenv("MODEL_TIMEOUT_SECONDS", "90")),
            max_tokens=int(os.getenv("MODEL_MAX_TOKENS", "3000")),
            response_format=os.getenv("RESPONSE_FORMAT", "json_schema").strip().lower(),
            token_param=os.getenv("TOKEN_PARAM", "max_tokens").strip(),
            temperature=float(os.getenv("MODEL_TEMPERATURE", "0"))
            if os.getenv("MODEL_TEMPERATURE", "0") != "" else None,
            send_tool_choice=os.getenv("SEND_TOOL_CHOICE", "0") == "1",
            input_price=float(os.environ["INPUT_USD_PER_MILLION"])
            if os.getenv("INPUT_USD_PER_MILLION") else None,
            output_price=float(os.environ["OUTPUT_USD_PER_MILLION"])
            if os.getenv("OUTPUT_USD_PER_MILLION") else None,
        )

ASR_ALLOWED_HOSTS = ("llm.uit.edu.vn", "llm.anlanh.space")


@dataclass(frozen=True)
class AsrSettings:
    """Speech-to-text gateway (OpenAI-compatible /asr/v1/audio/transcriptions), optional."""

    api_key: str = field(repr=False)
    base_url: str
    model: str = "whisper-1"
    language: str = "en"
    proxy: str | None = None
    timeout: float = 60
    max_bytes: int = 5_000_000

    @classmethod
    def load(cls):
        """Raises ValueError (Vietnamese message) when voice input is off or misconfigured."""
        load_dotenv(ROOT / ".env")
        if os.getenv("ASR_ENABLED", "1").strip().lower() in ("0", "false", "no", "off"):
            raise ValueError("Ghi âm chưa được bật trên máy chủ (ASR_ENABLED=0).")
        key = os.getenv("OPENAI_API_KEY", "")
        if not key:
            raise ValueError("Thiếu OPENAI_API_KEY trong .env của dự án.")
        base = os.getenv("ASR_BASE_URL", "").strip()
        if not base:  # same gateway host as the LLM unless told otherwise
            llm = urlparse(os.getenv("OPENAI_BASE_URL", Settings.base_url))
            base = f"{llm.scheme}://{llm.netloc}"
        base = base.rstrip("/")
        parsed = urlparse(base)
        if parsed.scheme != "https" or parsed.hostname not in ASR_ALLOWED_HOSTS:
            raise ValueError(
                "ASR_BASE_URL phải là HTTPS tới máy chủ được phép: " + ", ".join(ASR_ALLOWED_HOSTS))
        return cls(
            api_key=key, base_url=base,
            model=os.getenv("ASR_MODEL", cls.model).strip(),
            language=os.getenv("ASR_LANGUAGE", cls.language).strip(),
            proxy=os.getenv("MODEL_PROXY") or os.getenv("UIT_PROXY") or None,
            timeout=float(os.getenv("ASR_TIMEOUT_SECONDS", "60")),
            max_bytes=int(os.getenv("ASR_MAX_AUDIO_BYTES", str(cls.max_bytes))),
        )

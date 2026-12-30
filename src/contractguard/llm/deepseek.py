"""DeepSeek wire adapter. The gateway owns authorization, retries and accounting."""

import json
import os
import re
import shutil
from typing import Protocol

from contractguard.llm.models import GatewayError, Limits, Reply, Usage
from contractguard.process import run_process
from contractguard.registry import REPO_ROOT, unique_object

ENDPOINT = "https://api.deepseek.com/chat/completions"
MAX_RESPONSE_BYTES = 64 * 1024
ERROR_CODES = {
    400: "invalid_request",
    401: "authentication",
    402: "insufficient_balance",
    403: "authorization",
    422: "invalid_request",
    429: "rate_limit",
    500: "server_error",
    503: "overloaded",
    504: "gateway_timeout",
}


class Provider(Protocol):
    def send(self, model: str, system: str, user: str, limits: Limits) -> Reply: ...


def response_usage(value: object) -> Usage | None:
    if not isinstance(value, dict):
        return None
    try:
        usage = Usage(
            cached=value["prompt_cache_hit_tokens"],
            uncached=value["prompt_cache_miss_tokens"],
            output=value["completion_tokens"],
        )
    except (ValueError, KeyError):
        return None
    counts = (value.get("prompt_tokens"), value.get("total_tokens"))
    if not all(type(count) is int for count in counts) or counts != (
        usage.input_tokens,
        usage.input_tokens + usage.output,
    ):
        return None
    return usage


def parse_reply(body: bytes, model: str) -> Reply:
    try:
        value = json.loads(body, object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        return Reply(http_status=200, error="invalid_provider_response")
    if not isinstance(value, dict):
        return Reply(http_status=200, error="invalid_provider_response")
    usage = response_usage(value.get("usage"))
    raw_usage = value.get("usage")
    if isinstance(raw_usage, dict) and raw_usage.get("server_tool_use"):
        return Reply(http_status=200, usage=usage, error="unexpected_tool_usage")
    choices = value.get("choices")
    if value.get("model") != model:
        # The returned token counts are useful evidence but another model has unknown rates.
        return Reply(http_status=200, usage=usage, error="unexpected_model")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        return Reply(http_status=200, usage=usage, error="invalid_provider_response")
    choice = choices[0]
    message = choice.get("message")
    if not isinstance(message, dict) or message.get("role") != "assistant":
        return Reply(http_status=200, usage=usage, error="invalid_provider_response")
    if message.get("tool_calls") or message.get("function_call"):
        return Reply(http_status=200, usage=usage, finish="tool_calls")
    finish = choice.get("finish_reason")
    content = message.get("content")
    if finish == "stop":
        return Reply(content if isinstance(content, str) else None, usage, "stop", 200)
    if finish == "length":
        return Reply(usage=usage, finish="length", http_status=200)
    if finish == "content_filter":
        return Reply(usage=usage, finish="content_filter", http_status=200)
    return Reply(usage=usage, finish="other", http_status=200)


class DeepSeek:
    def __init__(self) -> None:
        key = os.environ.get("DEEPSEEK_API_KEY", "")
        if (
            not re.fullmatch(r"[A-Za-z0-9._~+/-]{12,256}", key)
            or key == "your_deepseek_api_key_here"
        ):
            raise GatewayError("missing_provider_credentials", disposition="abstained")
        binary = shutil.which("curl")
        if binary is None:
            raise GatewayError("transport_unavailable")
        self._key = key
        self._binary = binary

    def send(self, model: str, system: str, user: str, limits: Limits) -> Reply:
        payload = json.dumps(
            {
                "model": model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "thinking": {"type": "enabled" if limits.thinking else "disabled"},
                "response_format": {"type": "json_object"},
                "max_tokens": limits.output_tokens,
                "stream": False,
            }
        )
        # Put both the key and request body on stdin, not in argv, files or the child environment.
        private_config = (
            f"header = {json.dumps('Authorization: Bearer ' + self._key)}\n"
            'header = "Content-Type: application/json"\n'
            f"data-binary = {json.dumps(payload)}\n"
        ).encode()
        result = run_process(
            [
                self._binary,
                "--disable",
                "--config",
                "-",
                "--silent",
                "--noproxy",
                "*",
                "--proto",
                "=https",
                "--http1.1",
                "--retry",
                "0",
                "--max-time",
                str(limits.timeout_seconds),
                "--max-filesize",
                str(MAX_RESPONSE_BYTES),
                "--write-out",
                "\n%{http_code}\n%header{retry-after}",
                ENDPOINT,
            ],
            REPO_ROOT,
            limits.timeout_seconds,
            input_bytes=private_config,
        )
        if result.error == "timeout" or result.exit_code == 28:
            return Reply(error="provider_timeout")
        if result.error or result.exit_code != 0:
            return Reply(error="provider_network")
        try:
            body, status_text, retry_text = result.stdout.rsplit(b"\n", 2)
            status = int(status_text)
        except ValueError:
            return Reply(error="invalid_provider_response")
        if status != 200:
            # Unknown or unreasonably long Retry-After values suppress retries.
            retry_after = (
                int(retry_text)
                if re.fullmatch(rb"[0-9]{1,6}", retry_text)
                else (3 if retry_text else 0)
            )
            return Reply(
                http_status=status,
                error=ERROR_CODES.get(status, "provider_http_error"),
                retry_after=retry_after,
            )
        if len(body) > MAX_RESPONSE_BYTES:
            return Reply(http_status=200, error="invalid_provider_response")
        return parse_reply(body, model)

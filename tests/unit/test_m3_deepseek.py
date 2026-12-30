import json
import sys
from pathlib import Path

import pytest

from contractguard.__main__ import main
from contractguard.llm.deepseek import ENDPOINT, DeepSeek, parse_reply
from contractguard.llm.models import GatewayError, Limits, Usage
from contractguard.process import ProcessResult, run_process

KEY = "sk-synthetic-only-m3"


def response(*, include_usage: bool = True) -> bytes:
    value: dict[str, object] = {
        "model": "deepseek-flash",
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "{}",
                    "reasoning_content": "private-trace",
                },
                "finish_reason": "stop",
            }
        ],
    }
    if include_usage:
        value["usage"] = {
            "prompt_tokens": 25,
            "completion_tokens": 10,
            "total_tokens": 35,
            "prompt_cache_hit_tokens": 5,
            "prompt_cache_miss_tokens": 20,
        }
    return json.dumps(value).encode()


def test_deepseek_reads_specific_environment_and_privately_builds_wire_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", KEY)

    def simulate(
        command: list[str], cwd: Path, timeout: float, *, input_bytes: bytes
    ) -> ProcessResult:
        assert KEY not in repr(command) and "synthetic input" not in repr(command)
        assert command[1] == "--disable"
        assert command[command.index("--retry") + 1] == "0"
        assert command[-1] == ENDPOINT and timeout == 60
        config = input_bytes.decode().splitlines()
        assert json.loads(config[0].partition(" = ")[2]) == f"Authorization: Bearer {KEY}"
        payload = json.loads(json.loads(config[-1].partition(" = ")[2]))
        assert payload["messages"][1]["content"] == "synthetic input"
        assert payload["thinking"] == {"type": "disabled"}
        assert payload["response_format"] == {"type": "json_object"}
        assert payload["max_tokens"] == 2048 and payload["stream"] is False
        assert "tools" not in payload
        return ProcessResult(0, response() + b"\n200\n", b"", 0.1)

    monkeypatch.setattr("contractguard.llm.deepseek.run_process", simulate)
    reply = DeepSeek().send("deepseek-flash", "system", "synthetic input", Limits())
    assert reply.usage == Usage(cached=5, uncached=20, output=10)
    assert reply.finish == "stop" and reply.content == "{}"
    assert "private-trace" not in repr(reply) and KEY not in repr(reply)


@pytest.mark.parametrize(
    ("code", "reason"),
    [(401, "authentication"), (402, "insufficient_balance"), (429, "rate_limit")],
)
def test_http_errors_do_not_surface_response_bodies(
    monkeypatch: pytest.MonkeyPatch,
    code: int,
    reason: str,
) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", KEY)
    monkeypatch.setattr(
        "contractguard.llm.deepseek.run_process",
        lambda *args, **kwargs: ProcessResult(0, f"{KEY}\n{code}\n4".encode(), KEY.encode(), 0.2),
    )
    reply = DeepSeek().send("deepseek-flash", "system", "input", Limits())
    assert (reply.http_status, reply.error, reply.retry_after) == (code, reason, 4)
    assert reply.content is None and KEY not in repr(reply)


def test_missing_or_inconsistent_usage() -> None:
    assert parse_reply(response(include_usage=False), "deepseek-flash").usage is None
    malformed = response().replace(b'"total_tokens": 35', b'"total_tokens": 25')
    assert parse_reply(malformed, "deepseek-flash").usage is None


def test_credentials_have_no_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", KEY)
    with pytest.raises(GatewayError, match="missing_provider_credentials"):
        DeepSeek()


def test_subprocess_delivers_private_input_as_stdin(tmp_path: Path) -> None:
    result = run_process(
        [sys.executable, "-c", "import sys; print(len(sys.stdin.buffer.read()))"],
        tmp_path,
        3,
        input_bytes=b"private-marker" * 1000,
    )
    assert result.exit_code == 0 and result.stdout == b"14000\n"
    assert b"private-marker" not in result.stderr


@pytest.mark.parametrize("command", ["analyze", "run"])
def test_cli_registration_preserves_existing_and_new_commands(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], command: str
) -> None:
    monkeypatch.setattr(sys, "argv", ["contractguard", command, "--help"])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 0
    assert f"contractguard {command}" in capsys.readouterr().out

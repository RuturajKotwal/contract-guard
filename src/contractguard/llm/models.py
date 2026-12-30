"""Versioned proposal, configuration and usage contracts."""

from dataclasses import dataclass, field
from datetime import date
from typing import Annotated, Final, Literal

from pydantic import Field

from contractguard.models import EvidenceModel

PROMPT_VERSION: Final = "envelope-edit-v2"
SCHEMA_VERSION: Final = "2"
REPLAY_VERSION: Final = 2
MAX_EDIT_BYTES: Final = 256
type Mode = Literal["mock", "replay", "live"]
type MockCase = Literal["correct", "weak"]
type Positive = Annotated[int, Field(gt=0)]
type Nonnegative = Annotated[int, Field(ge=0, le=10_000_000)]
type ModelName = Literal["deepseek-flash", "deepseek-v4-pro"]


class Limits(EvidenceModel):
    # Integer USD nanodollars make reservation arithmetic exact.
    total_nano: Annotated[int, Field(gt=0, le=1_000_000_000)] = 1_000_000_000
    daily_nano: Annotated[int, Field(gt=0, le=250_000_000)] = 250_000_000
    run_nano: Annotated[int, Field(gt=0, le=20_000_000)] = 20_000_000
    input_tokens: Annotated[int, Field(gt=0, le=8000)] = 8000
    output_tokens: Annotated[int, Field(gt=0, le=2048)] = 2048
    attempts: Annotated[int, Field(gt=0, le=2)] = 2
    concurrent: Annotated[int, Field(gt=0, le=4)] = 1
    timeout_seconds: Annotated[float, Field(gt=0, le=60, allow_inf_nan=False)] = 60
    thinking: bool = False


class Rates(EvidenceModel):
    cached: Positive
    uncached: Positive
    output: Positive


class Pricing(EvidenceModel):
    version: str
    verified_on: date
    source: Literal["https://api-docs.deepseek.com/quick_start/pricing/"]
    currency_unit: Literal["USD nanodollars per token"]
    peak_rates: dict[str, Rates]


class Usage(EvidenceModel):
    cached: Nonnegative
    uncached: Nonnegative
    output: Nonnegative

    @property
    def input_tokens(self) -> int:
        return self.cached + self.uncached

    def cost(self, rates: Rates) -> int:
        return (
            self.cached * rates.cached + self.uncached * rates.uncached + self.output * rates.output
        )


class EditProposal(EvidenceModel):
    schema_version: Literal["2"]
    change_id: str = Field(min_length=1, max_length=128)
    original_code: str = Field(min_length=1, max_length=MAX_EDIT_BYTES, repr=False)
    replacement_code: str = Field(min_length=1, max_length=MAX_EDIT_BYTES, repr=False)
    confidence: Literal["high", "medium", "low"] | None = None


class Replay(EvidenceModel):
    version: Literal[2] = REPLAY_VERSION
    model: ModelName
    prompt_version: Literal["envelope-edit-v2"] = PROMPT_VERSION
    context_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    proposal: EditProposal


@dataclass(frozen=True)
class Reply:
    content: str | None = field(default=None, repr=False)
    usage: Usage | None = None
    finish: Literal["stop", "length", "content_filter", "tool_calls", "other"] | None = None
    http_status: int | None = None
    error: str | None = None
    retry_after: float = 0


class GatewayError(Exception):
    def __init__(
        self,
        code: str,
        *,
        disposition: Literal["abstained", "rejected", "infra_error"] = "infra_error",
    ) -> None:
        super().__init__(code)
        self.code = code
        self.disposition = disposition

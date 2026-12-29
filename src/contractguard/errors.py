from typing import Literal

from contractguard.models import Issue


class AnalysisError(Exception):
    def __init__(
        self,
        disposition: Literal["invalid_input", "unsupported_input", "infra_error"],
        code: str,
        message: str,
    ) -> None:
        super().__init__(message)
        self.disposition = disposition
        self.issue = Issue(code=code, message=message)

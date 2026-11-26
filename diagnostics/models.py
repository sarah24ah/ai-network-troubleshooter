"""Small shared data structures for collecting evidence before interpreting it."""

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Target:
    scheme: str
    host: str
    port: int
    request_path: str
    display_url: str
    authority: str


@dataclass
class CheckResult:
    name: str
    status: str
    duration_ms: float
    summary: str
    evidence: dict[str, Any] = field(default_factory=dict)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["duration_ms"] = round(self.duration_ms, 2)
        return result

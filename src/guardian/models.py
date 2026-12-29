from dataclasses import dataclass, field, asdict
from enum import Enum

class Verdict(str, Enum):
    PROMOTE = "promote"
    HOLD = "hold"
    ROLLBACK = "rollback"

@dataclass
class MetricSnapshot:
    error_rate_pct: float
    p95_latency_ms: float
    cpu_saturation_pct: float = 0.0
    dynatrace_problems: int = 0
    dynatrace_max_severity: str = "none"  # none|performance|error|availability
    source: str = "mock"

@dataclass
class ReleaseContext:
    app: str
    namespace: str = "default"
    rollout: str = ""
    canary_weight_pct: int = 10
    version: str = "unknown"
    def __post_init__(self):
        self.rollout = self.rollout or self.app

@dataclass
class Decision:
    verdict: Verdict
    reasons: list = field(default_factory=list)
    requires_approval: bool = True
    context: dict = field(default_factory=dict)
    metrics: dict = field(default_factory=dict)
    def to_dict(self):
        d = asdict(self); d["verdict"] = self.verdict.value; return d

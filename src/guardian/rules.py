from dataclasses import dataclass
from .models import Decision, MetricSnapshot, ReleaseContext, Verdict

@dataclass
class Thresholds:
    max_error_rate_pct: float = 2.0
    rollback_error_rate_pct: float = 5.0
    max_p95_latency_ms: float = 800.0
    rollback_p95_latency_ms: float = 2000.0
    max_cpu_saturation_pct: float = 85.0

def evaluate(ctx: ReleaseContext, m: MetricSnapshot, t: Thresholds = Thresholds()) -> Decision:
    reasons, verdict = [], Verdict.PROMOTE
    def escalate(v, why):
        nonlocal verdict
        reasons.append(why)
        order = {Verdict.PROMOTE:0, Verdict.HOLD:1, Verdict.ROLLBACK:2}
        if order[v] > order[verdict]: verdict = v
    if m.error_rate_pct >= t.rollback_error_rate_pct:
        escalate(Verdict.ROLLBACK, f"error rate {m.error_rate_pct}% >= rollback {t.rollback_error_rate_pct}%")
    elif m.error_rate_pct > t.max_error_rate_pct:
        escalate(Verdict.HOLD, f"error rate {m.error_rate_pct}% > {t.max_error_rate_pct}%")
    if m.p95_latency_ms >= t.rollback_p95_latency_ms:
        escalate(Verdict.ROLLBACK, f"p95 {m.p95_latency_ms}ms >= rollback {t.rollback_p95_latency_ms}ms")
    elif m.p95_latency_ms > t.max_p95_latency_ms:
        escalate(Verdict.HOLD, f"p95 {m.p95_latency_ms}ms > {t.max_p95_latency_ms}ms")
    if m.cpu_saturation_pct > t.max_cpu_saturation_pct:
        escalate(Verdict.HOLD, f"cpu saturation {m.cpu_saturation_pct}% > {t.max_cpu_saturation_pct}%")
    if m.dynatrace_max_severity in ("availability", "error") and m.dynatrace_problems > 0:
        escalate(Verdict.ROLLBACK, f"Dynatrace {m.dynatrace_max_severity} problem(s): {m.dynatrace_problems}")
    elif m.dynatrace_problems > 0:
        escalate(Verdict.HOLD, f"Dynatrace open problem(s): {m.dynatrace_problems}")
    if verdict == Verdict.PROMOTE:
        reasons.append("all canary signals within thresholds")
    # Safety: rollback/promote always need human approval by default
    return Decision(verdict, reasons, True, vars(ctx), vars(m))

"""Dynatrace adapter. Real tenant only via env vars; otherwise deterministic mock.
No secrets in code. Env: DT_TENANT_URL (https://<env>.live.dynatrace.com), DT_API_TOKEN.
Token scopes needed (least privilege): problems.read, metrics.read, entities.read.
"""
import json, os, urllib.request
from .models import MetricSnapshot

MOCK = {
    "healthy":  MetricSnapshot(0.4, 320, 45, 0, "none", "mock-dynatrace"),
    "degraded": MetricSnapshot(3.1, 950, 72, 1, "performance", "mock-dynatrace"),
    "critical": MetricSnapshot(7.8, 2400, 91, 2, "availability", "mock-dynatrace"),
}

class DynatraceAdapter:
    def __init__(self, tenant_url=None, token=None):
        self.tenant = (tenant_url or os.getenv("DT_TENANT_URL", "")).rstrip("/")
        self.token = token or os.getenv("DT_API_TOKEN", "")
    @property
    def live(self): return bool(self.tenant and self.token)
    def _get(self, path):
        req = urllib.request.Request(self.tenant + path,
            headers={"Authorization": f"Api-Token {self.token}", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as r:  # nosec - operator-supplied tenant
            return json.load(r)
    def snapshot(self, app: str, scenario: str = "healthy") -> MetricSnapshot:
        if not self.live:
            if scenario not in MOCK: raise ValueError(f"unknown scenario {scenario}; choose {list(MOCK)}")
            return MOCK[scenario]
        # Live: open problems for the app; metrics query is tenant-specific, so
        # error/latency default to 0 and must be wired to your service entity selector.
        data = self._get("/api/v2/problems?problemSelector=status(OPEN)")
        problems = data.get("problems", [])
        sev = "none"
        for p in problems:
            s = (p.get("severityLevel") or "").lower()
            if s in ("availability", "error"): sev = s; break
            if s: sev = s
        return MetricSnapshot(0.0, 0.0, 0.0, len(problems), sev, "dynatrace-live")

import argparse, json, sys
from .argo import action_command, analysis_template, kargo_gate
from .audit import append_audit
from .dynatrace import DynatraceAdapter
from .explain import explain
from .models import ReleaseContext, Verdict
from .rules import evaluate
from .environments import ENVIRONMENTS, get_environment

def main(argv=None):
    p = argparse.ArgumentParser(prog="guardian", description="AKS Release Guardian")
    sub = p.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("evaluate"); e.add_argument("--app", default="checkout")
    e.add_argument("--namespace", default=None); e.add_argument("--env", default="prod", choices=list(ENVIRONMENTS)); e.add_argument("--scenario", default="healthy",
        choices=["healthy", "degraded", "critical"])
    e.add_argument("--approve", action="store_true", help="record human approval (dry-run action only)")
    e.add_argument("--audit", default="audit.jsonl"); e.add_argument("--ollama", action="store_true")
    e.add_argument("--exit-code", action="store_true", help="exit 1 unless promote (Argo AnalysisRun)")
    r = sub.add_parser("render"); r.add_argument("--app", default="checkout"); r.add_argument("--namespace", default=None); r.add_argument("--env", default="prod", choices=list(ENVIRONMENTS))
    a = p.parse_args(argv)
    env=get_environment(a.env); ctx = ReleaseContext(a.app, a.namespace or env.namespace)
    if a.cmd == "render":
        print(analysis_template(ctx)); print("---"); print(kargo_gate(ctx)); return 0
    snap = DynatraceAdapter().snapshot(a.app, a.scenario)
    d = evaluate(ctx, snap, env.thresholds)
    print(json.dumps(d.to_dict(), indent=2))
    print(explain(d, a.ollama))
    print("Dry-run action (not executed):", action_command(ctx, d))
    append_audit(a.audit, d, approved=bool(a.approve), actor="human" if a.approve else "guardian")
    print(f"Audit appended to {a.audit}; approved={bool(a.approve)}")
    if a.exit_code and d.verdict != Verdict.PROMOTE: return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())

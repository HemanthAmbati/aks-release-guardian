"""Kubernetes-hosted Guardian service (stdlib only). Endpoints:
GET /healthz, GET /decisions/latest?app=checkout&env=prod&scenario=healthy,
POST /evaluate {app,env,scenario,approve}. Approval recorded, action dry-run only."""
import json, os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
from .argo import action_command
from .audit import append_audit
from .dynatrace import DynatraceAdapter
from .environments import get_environment
from .explain import explain
from .models import ReleaseContext
from .rules import evaluate
def decide(app="checkout", env_name="prod", scenario="healthy", approve=False):
    env=get_environment(env_name); ctx=ReleaseContext(app, env.namespace)
    d=evaluate(ctx, DynatraceAdapter().snapshot(app, scenario), env.thresholds)
    out=d.to_dict(); out.update(environment=env.name, approved=bool(approve),
        explanation=explain(d), dry_run_action=action_command(ctx,d))
    append_audit(os.getenv("AUDIT_PATH","/tmp/guardian-audit.jsonl"), d, approved=bool(approve))
    return out
class Handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b=json.dumps(obj).encode(); self.send_response(code)
        self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        u=urlparse(self.path); q={k:v[0] for k,v in parse_qs(u.query).items()}
        if u.path=="/healthz": return self._send(200,{"ok":True,"service":"aks-release-guardian"})
        if u.path=="/decisions/latest":
            try: return self._send(200,decide(q.get("app","checkout"),q.get("env","prod"),q.get("scenario","healthy")))
            except Exception as e: return self._send(400,{"error":str(e)})
        return self._send(404,{"error":"not found"})
    def do_POST(self):
        if urlparse(self.path).path!="/evaluate": return self._send(404,{"error":"not found"})
        try:
            body=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))) or b"{}")
            return self._send(200,decide(body.get("app","checkout"),body.get("env","prod"),body.get("scenario","healthy"),body.get("approve",False)))
        except Exception as e: return self._send(400,{"error":str(e)})
    def log_message(self,*a): pass
def main(): HTTPServer(("0.0.0.0",int(os.getenv("PORT","8080"))),Handler).serve_forever()
if __name__=="__main__": main()

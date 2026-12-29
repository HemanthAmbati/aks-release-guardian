"""Argo Rollouts + Kargo integration helpers (render + dry-run commands only)."""
from .models import Decision, ReleaseContext, Verdict

def analysis_template(ctx: ReleaseContext) -> str:
    return f"""apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: {ctx.app}-guardian
  namespace: {ctx.namespace}
spec:
  metrics:
  - name: guardian-verdict
    interval: 1m
    count: 3
    failureLimit: 1
    provider:
      job:
        spec:
          template:
            spec:
              restartPolicy: Never
              containers:
              - name: guardian
                image: aks-release-guardian:0.1.0
                args: ["evaluate", "--app", "{ctx.app}", "--namespace", "{ctx.namespace}", "--exit-code"]
                env:
                - name: DT_TENANT_URL
                  valueFrom: {{secretKeyRef: {{name: dynatrace, key: tenant-url}}}}
                - name: DT_API_TOKEN
                  valueFrom: {{secretKeyRef: {{name: dynatrace, key: api-token}}}}
"""

def kargo_gate(ctx: ReleaseContext) -> str:
    return f"""# Kargo: require Guardian approval before promotion to prod
apiVersion: kargo.akuity.io/v1alpha1
kind: Stage
metadata:
  name: prod
  namespace: {ctx.namespace}
spec:
  requestedFreight:
  - origin: {{kind: Warehouse, name: {ctx.app}}}
  promotionTemplate:
    spec:
      steps:
      - uses: argocd-update
        config:
          apps:
          - name: {ctx.app}
            sources: [{{repoURL: https://example.invalid/repo.git}}]
      # Manual verification gate: Guardian verdict must be promote + human approval
      - uses: http
        config:
          method: GET
          url: http://guardian.{ctx.namespace}.svc/decisions/latest?app={ctx.app}
          successExpression: response.body.verdict == 'promote' && response.body.approved == true
"""

def action_command(ctx: ReleaseContext, d: Decision) -> str:
    """Dry-run command a human/CI would run after approval. Never executed here."""
    if d.verdict == Verdict.ROLLBACK:
        return f"kubectl argo rollouts abort {ctx.rollout} -n {ctx.namespace}  # then undo to stable"
    if d.verdict == Verdict.PROMOTE:
        return f"kubectl argo rollouts promote {ctx.rollout} -n {ctx.namespace}"
    return f"kubectl argo rollouts pause {ctx.rollout} -n {ctx.namespace}"

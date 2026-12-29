# AKS Release Guardian

Safe canary decisions for AKS: reads Dynatrace signals, applies a rules engine,
explains the verdict in plain English, requires human approval, and writes an
audit log. Integrates with **Argo Rollouts** (AnalysisTemplate) and **Kargo**
(promotion gate). Built to show AI-platform engineering beyond a chatbot:
controlled release, observability, safety gates and auditability.
It does **not** claim production LLMOps/AgentOps.

## Why employers care
- Canary at 10% -> Guardian checks error rate, p95 latency, saturation and
  Dynatrace problems -> promote / hold / rollback recommendation.
- No auto-rollback without approval (false-rollback protection).
- Every decision is audited (JSONL) with reasons and metrics.
- Optional local Ollama explanation (llama3.2:3b), zero cloud cost.

## Tools required
| Tool | Needed for | Cost |
|---|---|---|
| Python 3.10+ | run Guardian + tests | free |
| Dynatrace tenant + API token | live signals (mock works without) | existing tenant |
| AKS / kind / minikube | run Rollout demo | free locally |
| Argo Rollouts (+ kubectl plugin) | canary + AnalysisRun | free |
| Argo CD | GitOps sync | free |
| Kargo | promotion gate between stages | free |
| Ollama + llama3.2:3b (optional) | local AI explanation | free |

Dynatrace token scopes (least privilege): `problems.read`, `metrics.read`,
`entities.read`. Supply only via environment / Kubernetes Secret, never in code:
`DT_TENANT_URL`, `DT_API_TOKEN`. Without them, deterministic mock scenarios run.

## Quick start (mock, zero cost)
```bash
export PYTHONPATH=src
python3 -m guardian.cli evaluate --app checkout --scenario healthy
python3 -m guardian.cli evaluate --app checkout --scenario degraded
python3 -m guardian.cli evaluate --app checkout --scenario critical --approve
python3 -m guardian.cli render --app checkout --namespace prod
bash examples/demo.sh
python3 -m unittest discover -s tests -v
```

## Integration steps
1. Deploy sample app as Argo Rollout (`k8s/rollout.yaml`), canary steps 10/50/100.
2. Render + apply AnalysisTemplate: `guardian render` (secret refs only).
3. Create Dynatrace secret in cluster (tenant URL + token), RBAC: Guardian job
   needs no write access to Rollouts; approval action stays with human/CI.
4. Wire live Dynatrace metrics: set your service entity selector for error
   rate / p95 (tenant-specific) in `dynatrace.py`; problems API already wired.
5. Add Kargo Stage gate (`guardian render` output) so prod promotion needs
   verdict=promote and approved=true.
6. Ship audit.jsonl to your log store; review holds/rollbacks weekly, tune thresholds.

## Considerations
Safety (approval before promote/rollback), false positives (hold before
rollback, failureLimit), RBAC least privilege, secret handling, Dynatrace
API rate limits, cost (mock/local = 0), and honest scope: rules + explanation,
not autonomous production agent.

## Layout
`src/guardian/` models, rules, dynatrace adapter, argo/kargo render, explain,
audit, cli. `tests/` unittest suite. `k8s/` sample Rollout. `examples/demo.sh`.

## End-to-end: 4 environments
| Env | Namespace | Replicas | Canary | Promotion |
|---|---|---|---|---|
| dev | checkout-dev | 1 | 50/100 | Argo CD auto-sync |
| preprod | checkout-preprod | 2 | 25/50/100 | Kargo gate + approval |
| prod | checkout-prod | 4 | 10/25/50/100 | Kargo gate + approval, strictest thresholds |
| dr | checkout-dr | 2 | 10/50/100 | manual failover only, never auto-promoted |

Flow: GitHub -> Kargo Warehouse -> dev -> preprod -> prod -> Argo CD
(`deploy/argocd/`) syncs Kustomize overlays (`deploy/overlays/<env>`) ->
Argo Rollouts canary from scratch (`deploy/base/rollout.yaml`, stable/canary
Services, AnalysisTemplate at each step) -> Guardian job/service
(`deploy/base/guardian.yaml`, hosted HTTP `/healthz`, `/decisions/latest`,
`/evaluate`) reads Dynatrace via `DT_TENANT_URL`/`DT_API_TOKEN` secret refs
only -> promote/hold/rollback, human approval, JSONL audit.
Sample app: `app/checkout/`. Docs: `docs/architecture.md`, `docs/runbook.md`.
CLI per env: `python3 -m guardian.cli evaluate --env prod --scenario critical`

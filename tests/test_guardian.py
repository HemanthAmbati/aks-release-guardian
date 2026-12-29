import sys, pathlib, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from guardian.argo import action_command, analysis_template, kargo_gate
from guardian.audit import append_audit
from guardian.cli import main
from guardian.dynatrace import DynatraceAdapter
from guardian.models import MetricSnapshot, ReleaseContext, Verdict
from guardian.rules import evaluate

CTX = ReleaseContext("checkout", "prod")
class TestGuardian(unittest.TestCase):
    def test_healthy_promote(self):
        self.assertEqual(evaluate(CTX, DynatraceAdapter().snapshot("x","healthy")).verdict, Verdict.PROMOTE)
    def test_degraded_hold(self):
        self.assertEqual(evaluate(CTX, DynatraceAdapter().snapshot("x","degraded")).verdict, Verdict.HOLD)
    def test_critical_rollback(self):
        d = evaluate(CTX, DynatraceAdapter().snapshot("x","critical"))
        self.assertEqual(d.verdict, Verdict.ROLLBACK); self.assertTrue(d.requires_approval)
        self.assertIn("abort", action_command(CTX, d))
    def test_dynatrace_availability_rollback(self):
        m = MetricSnapshot(0.1, 100, 10, 1, "availability")
        self.assertEqual(evaluate(CTX, m).verdict, Verdict.ROLLBACK)
    def test_mock_no_secret_needed(self):
        self.assertFalse(DynatraceAdapter("", "").live)
    def test_render_contains_secret_refs_not_secrets(self):
        y = analysis_template(CTX) + kargo_gate(CTX)
        self.assertIn("secretKeyRef", y); self.assertNotIn("Api-Token", y)
    def test_audit_and_cli_exit_code(self):
        with tempfile.TemporaryDirectory() as td:
            audit = f"{td}/audit.jsonl"
            self.assertEqual(main(["evaluate","--scenario","healthy","--audit",audit,"--exit-code"]), 0)
            self.assertEqual(main(["evaluate","--scenario","critical","--audit",audit,"--exit-code"]), 1)
            self.assertEqual(len(open(audit).readlines()), 2)

class TestEnvironmentsAndManifests(unittest.TestCase):
    def test_four_envs_and_promotion_order(self):
        from guardian.environments import ENVIRONMENTS, PROMOTION_ORDER, get_environment
        self.assertEqual(set(ENVIRONMENTS), {"dev","preprod","prod","dr"})
        self.assertEqual(PROMOTION_ORDER, ["dev","preprod","prod"])
        self.assertLess(get_environment("prod").thresholds.max_error_rate_pct,
                        get_environment("dev").thresholds.max_error_rate_pct)
        with self.assertRaises(ValueError): get_environment("qa")
    def test_manifests_cover_envs_no_secrets(self):
        root = pathlib.Path(__file__).parents[1]
        for env in ["dev","preprod","prod","dr"]:
            self.assertTrue((root/f"deploy/overlays/{env}/kustomization.yaml").exists(), env)
        blob = "".join(p.read_text() for p in (root/"deploy").rglob("*.yaml"))
        for needle in ["kind: Rollout","kind: Application","kind: Stage","secretKeyRef","checkout-dr"]:
            self.assertIn(needle, blob)
        self.assertNotIn("Api-Token ", blob)
    def test_server_decide(self):
        from guardian.server import decide
        out = decide("checkout","prod","critical",approve=False)
        self.assertEqual(out["verdict"],"rollback"); self.assertEqual(out["environment"],"prod")
if __name__ == "__main__": unittest.main()

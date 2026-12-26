from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "deploy-cloudflare.yml"


class DeploymentWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = WORKFLOW.read_text(encoding="utf-8")

    def test_deployment_is_manual_and_serialized(self):
        self.assertIn("workflow_dispatch:", self.source)
        self.assertIn("group: earnpilot-production-deploy", self.source)
        self.assertIn("cancel-in-progress: false", self.source)

    def test_all_required_secrets_are_checked_before_deployment(self):
        for secret in (
            "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID",
            "CLOUDFLARE_D1_DATABASE_ID", "TELEGRAM_BOT_TOKEN",
            "OWNER_TELEGRAM_ID", "TELEGRAM_WEBHOOK_SECRET",
            "TELEGRAM_WEBHOOK_URL",
        ):
            self.assertIn(secret, self.source)
        self.assertIn("CLOUDFLARE_D1_DATABASE_ID must be a UUID", self.source)
        self.assertIn("OWNER_TELEGRAM_ID must be numeric", self.source)
        self.assertIn("D1 database ID placeholder remains", self.source)

    def test_deployment_checks_worker_health_and_telegram_api_result(self):
        self.assertIn("Verify deployed Worker health", self.source)
        self.assertIn('\"$WORKER_BASE_URL/health\"', self.source)
        self.assertIn("jq -e '.ok == true and .app == \"EarnPilot\"'", self.source)
        self.assertIn("Register Telegram webhook and verify Telegram response", self.source)
        self.assertIn("jq -e '.ok == true and .result == true'", self.source)

    def test_production_deploy_requires_explicit_secrets_and_does_not_print_them(self):
        self.assertIn("set -euo pipefail", self.source)
        self.assertIn("printf '%s' \"$TELEGRAM_BOT_TOKEN\" | npx wrangler secret put", self.source)
        self.assertNotIn("echo \"$TELEGRAM_BOT_TOKEN\"", self.source)


if __name__ == "__main__":
    unittest.main()

"""Checks of the Helm chart's PodDisruptionBudget.

The render tests run only when helm and PyYAML are available; the template checks need no tools.
"""

import os
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHART = os.path.join(ROOT, "deploy")
PDB_TEMPLATE = os.path.join(CHART, "templates", "poddisruptionbudget.yaml")
HELM = shutil.which("helm")

try:
    import yaml
except ImportError:  # PyYAML is not a dependency of the service
    yaml = None


class PodDisruptionBudgetTemplateTest(unittest.TestCase):
    def setUp(self):
        with open(PDB_TEMPLATE, encoding="utf-8") as f:
            self.text = f.read()

    def test_kind_and_api_version(self):
        self.assertIn("apiVersion: policy/v1\n", self.text)
        self.assertIn("kind: PodDisruptionBudget\n", self.text)

    def test_selector_uses_deployment_selector_labels(self):
        self.assertIn(
            "  selector:\n    matchLabels:\n"
            '      {{- include "inventory.selectorLabels" . | nindent 6 }}\n',
            self.text,
        )

    def test_max_unavailable_one_without_min_available(self):
        self.assertIn("  maxUnavailable: 1\n", self.text)
        self.assertNotIn("minAvailable", self.text)

    def test_unhealthy_pods_can_always_be_evicted(self):
        self.assertIn("  unhealthyPodEvictionPolicy: AlwaysAllow\n", self.text)


@unittest.skipUnless(HELM and yaml, "helm or PyYAML is not installed")
class PodDisruptionBudgetRenderTest(unittest.TestCase):
    def render(self, *values):
        args = [HELM, "template", "rel-1", CHART, "--set", "image.tag=abc123"]
        for v in values:
            args += ["--set", v]
        out = subprocess.run(args, check=True, capture_output=True, text=True).stdout
        return [d for d in yaml.safe_load_all(out) if d]

    def check(self, *values):
        docs = self.render(*values)
        pdbs = [d for d in docs if d["kind"] == "PodDisruptionBudget"]
        self.assertEqual(len(pdbs), 1)
        pdb = pdbs[0]
        self.assertEqual(pdb["apiVersion"], "policy/v1")
        deployment = next(d for d in docs if d["kind"] == "Deployment")
        self.assertEqual(
            pdb["spec"]["selector"]["matchLabels"],
            deployment["spec"]["selector"]["matchLabels"],
        )
        self.assertEqual(
            pdb["spec"]["selector"]["matchLabels"],
            {"app.kubernetes.io/name": "inventory", "app.kubernetes.io/instance": "rel-1"},
        )
        self.assertEqual(pdb["spec"]["maxUnavailable"], 1)
        self.assertNotIn("minAvailable", pdb["spec"])
        self.assertEqual(pdb["spec"]["unhealthyPodEvictionPolicy"], "AlwaysAllow")

    def test_default_values(self):
        self.check()

    def test_three_replicas(self):
        self.check("replicas=3")


if __name__ == "__main__":
    unittest.main()

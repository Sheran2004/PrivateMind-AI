import unittest

from unittest.mock import patch

from backend.app.engines.adaptive_engine import (
    select_execution_plan
)


class AdaptiveEngineTests(unittest.TestCase):

    def simulate(self, ram, vram, model="auto"):

        resources = {
            "ram_available_gb": ram,
            "vram_available_gb": vram,
            "gpu_available": vram is not None
        }

        with patch(
            "backend.app.engines.adaptive_engine.get_hardware_resources",
            return_value=resources
        ):
            return select_execution_plan(model)

    def test_auto_balanced(self):

        plan = self.simulate(3.0, 3.5)

        self.assertEqual(plan["status"], "ready")
        self.assertEqual(plan["mode"], "balanced")
        self.assertEqual(plan["model"], "qwen2.5:3b")

    def test_auto_lightweight(self):

        plan = self.simulate(0.9, 3.5)

        self.assertEqual(plan["status"], "ready")
        self.assertEqual(plan["mode"], "lightweight")
        self.assertEqual(plan["model"], "qwen2.5:1.5b")

    def test_auto_cpu_fallback(self):

        plan = self.simulate(3.0, None)

        self.assertEqual(plan["status"], "ready")
        self.assertEqual(plan["model"], "qwen2.5:1.5b")

    def test_auto_resource_pressure(self):

        plan = self.simulate(0.4, 0.5)

        self.assertEqual(plan["status"], "resource_pressure")
        self.assertIsNone(plan["model"])

    def test_manual_lightweight_ready(self):

        plan = self.simulate(
            0.9, 3.0, "qwen2.5:1.5b"
        )

        self.assertEqual(plan["status"], "ready")
        self.assertEqual(plan["mode"], "manual")
        self.assertEqual(plan["num_predict"], 256)
        self.assertEqual(plan["keep_alive"], 0)

    def test_manual_lightweight_blocked(self):

        plan = self.simulate(
            0.3, 0.2, "qwen2.5:1.5b"
        )

        self.assertEqual(plan["status"], "resource_pressure")

    def test_manual_balanced_ready(self):

        plan = self.simulate(
            3.0, 3.5, "qwen2.5:3b"
        )

        self.assertEqual(plan["status"], "ready")
        self.assertEqual(plan["mode"], "manual")
        self.assertEqual(plan["num_predict"], 512)

    def test_manual_balanced_low_ram(self):

        plan = self.simulate(
            0.9, 3.5, "qwen2.5:3b"
        )

        self.assertEqual(plan["status"], "resource_pressure")

    def test_manual_balanced_low_vram(self):

        plan = self.simulate(
            3.0, 1.0, "qwen2.5:3b"
        )

        self.assertEqual(plan["status"], "resource_pressure")

    def test_manual_balanced_no_gpu(self):

        plan = self.simulate(
            4.0, None, "qwen2.5:3b"
        )

        self.assertEqual(plan["status"], "resource_pressure")

    def test_invalid_model(self):

        with self.assertRaises(ValueError):

            self.simulate(4.0, 4.0, "unknown-model")


if __name__ == "__main__":

    unittest.main(verbosity=2)
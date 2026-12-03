"""Unit tests for N01 core configuration, discovery, and packaging."""

import unittest

from n01.config import LLMConfig, load_settings
from n01.discovery.engine import FeatureDiscoveryEngine
from n01.models import RepositoryAnalysis


class TestN01Core(unittest.TestCase):
    def test_zero_cost_policy_rejects_paid_provider(self) -> None:
        with self.assertRaises(ValueError):
            LLMConfig(provider="openai")

    def test_zero_cost_policy_rejects_remote_endpoint(self) -> None:
        with self.assertRaises(ValueError):
            LLMConfig(provider="ollama", base_url="https://api.example.com")

    def test_load_settings_defaults(self) -> None:
        settings = load_settings()
        self.assertTrue(settings.project.zero_cost_policy)
        self.assertEqual(settings.llm.provider, "ollama")
        self.assertEqual(settings.llm.model, "qwen2.5-coder:3b")
        self.assertEqual(settings.llm.num_ctx, 4096)

    def test_deterministic_discovery_returns_five_distinct_features(self) -> None:
        settings = load_settings()
        engine = FeatureDiscoveryEngine(settings)
        analysis = RepositoryAnalysis(
            repo_name="zod",
            commit_hash="e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653",
            package_manager="pnpm",
            test_runner="vitest",
            public_exports=["string", "number", "object"],
        )
        items = engine._filter_and_rank(engine._deterministic_candidates(), analysis)
        self.assertEqual(len(items), 5)
        self.assertEqual(len({i.category for i in items}), 5)


if __name__ == "__main__":
    unittest.main()

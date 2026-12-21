# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for infrastructure/api/providers.py — provider factories and surface roots."""

from __future__ import annotations

import pytest

from vibey.infrastructure.claudeloop.controllers.providers import Providers


class TestProviderFactories:
    def test_all_providers_present(self) -> None:
        expected = {
            "first-party",
            "aws",
            "google-cloud",
            "foundry",
            "bedrock",
            "bedrock-mantle",
            "vertex",
        }
        assert set(Providers.PROVIDER_FACTORIES.keys()) == expected

    def test_full_tree_providers(self) -> None:
        assert "first-party" in Providers.FULL_TREE_PROVIDERS
        assert "aws" in Providers.FULL_TREE_PROVIDERS

    def test_limited_tree_providers(self) -> None:
        assert "bedrock" in Providers.LIMITED_TREE_PROVIDERS
        assert "vertex" in Providers.LIMITED_TREE_PROVIDERS


class TestBuildClient:
    def test_unknown_provider_raises(self) -> None:
        with pytest.raises(ValueError, match="unknown provider"):
            Providers.build_client("nonexistent")

    def test_first_party_returns_client(self, monkeypatch) -> None:
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-fake-key")
        client = Providers.build_client("first-party")
        assert client is not None


class TestSurfaceRootsForProvider:
    def test_full_tree(self) -> None:
        roots = Providers.surface_roots_for_provider("first-party")
        assert "messages" in roots
        assert "models" in roots

    def test_limited_tree(self) -> None:
        roots = Providers.surface_roots_for_provider("bedrock")
        assert "messages" in roots
        assert "models" not in roots

    def test_unknown_raises(self) -> None:
        with pytest.raises(ValueError, match="unknown provider"):
            Providers.surface_roots_for_provider("bogus")

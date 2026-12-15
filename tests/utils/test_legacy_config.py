# Copyright (c) 2025 ByteDance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

import unittest

from trae_agent.utils.legacy_config import LegacyConfig


class TestLegacyConfigNullValues(unittest.TestCase):
    def test_explicit_nulls_are_treated_as_missing(self):
        config = LegacyConfig(
            {
                "default_provider": "openai",
                "enable_lakeview": False,
                "model_providers": {
                    "openai": {
                        "model": None,
                        "api_key": None,
                        "base_url": None,
                        "api_version": None,
                    }
                },
            }
        )

        provider = config.model_providers["openai"]
        self.assertEqual(provider.model, "")
        self.assertEqual(provider.api_key, "")
        self.assertIsNone(provider.base_url)
        self.assertIsNone(provider.api_version)

    def test_non_null_values_are_preserved(self):
        config = LegacyConfig(
            {
                "default_provider": "openai",
                "enable_lakeview": False,
                "model_providers": {
                    "openai": {
                        "model": "gpt-4o",
                        "api_key": "test-key",
                        "base_url": "https://example.com/v1",
                        "api_version": "2024-02-01",
                    }
                },
            }
        )

        provider = config.model_providers["openai"]
        self.assertEqual(provider.model, "gpt-4o")
        self.assertEqual(provider.api_key, "test-key")
        self.assertEqual(provider.base_url, "https://example.com/v1")
        self.assertEqual(provider.api_version, "2024-02-01")


if __name__ == "__main__":
    unittest.main()

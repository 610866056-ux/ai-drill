import unittest

from packages.config.settings import Settings
from packages.llm.router import LiteLLMRouter


class LiteLLMRouterTests(unittest.TestCase):
    def test_resolves_provider_prefixed_model_for_openai_compatible_base(self):
        settings = Settings(
            enable_model_routing=False,
            litellm_model="deepseek-chat",
            litellm_api_base="https://example.com/v1",
            openai_api_key="",
        )
        router = LiteLLMRouter(settings)
        result = router.generate_text(system_prompt="s", user_prompt="u")
        self.assertFalse(result["ok"])
        self.assertEqual(result["model"], "openai/deepseek-chat")


if __name__ == "__main__":
    unittest.main()

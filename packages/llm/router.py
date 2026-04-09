from typing import Any

from packages.config.settings import Settings


class LiteLLMRouter:
    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    def enabled(self) -> bool:
        return bool(self.settings.enable_model_routing and self.settings.openai_api_key)

    def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 500,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        resolved_model = self.settings.litellm_model
        if "/" not in resolved_model and self.settings.litellm_api_base:
            # OpenAI-compatible gateways (including many DeepSeek setups) require provider prefix.
            resolved_model = f"openai/{resolved_model}"

        if not self.enabled:
            return {
                "ok": False,
                "reason": "model_routing_disabled_or_missing_key",
                "model": resolved_model,
                "text": "",
            }

        try:
            from litellm import completion
        except Exception as exc:  # pragma: no cover
            return {
                "ok": False,
                "reason": f"litellm_import_error: {exc}",
                "model": resolved_model,
                "text": "",
            }

        kwargs = {
            "model": resolved_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "api_key": self.settings.openai_api_key,
        }
        if self.settings.litellm_api_base:
            kwargs["api_base"] = self.settings.litellm_api_base

        try:
            response = completion(**kwargs)
            text = response.choices[0].message.content if response and response.choices else ""
            return {
                "ok": True,
                "reason": "success",
                "model": resolved_model,
                "text": text or "",
            }
        except Exception as exc:  # pragma: no cover
            return {
                "ok": False,
                "reason": f"completion_error: {exc}",
                "model": resolved_model,
                "text": "",
            }

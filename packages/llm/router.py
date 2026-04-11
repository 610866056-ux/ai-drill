from typing import Any
import threading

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
            "timeout": max(1.0, float(self.settings.litellm_request_timeout_seconds)),
            "num_retries": max(0, int(self.settings.litellm_max_retries)),
        }
        if self.settings.litellm_api_base:
            kwargs["api_base"] = self.settings.litellm_api_base

        try:
            response = self._call_with_hard_timeout(
                completion_fn=completion,
                kwargs=kwargs,
                timeout_seconds=max(3.0, float(self.settings.litellm_request_timeout_seconds) + 2.0),
            )
            text = response.choices[0].message.content if response and response.choices else ""
            return {
                "ok": True,
                "reason": "success",
                "model": resolved_model,
                "text": text or "",
            }
        except TimeoutError as exc:  # pragma: no cover
            return {
                "ok": False,
                "reason": f"completion_timeout: {exc}",
                "model": resolved_model,
                "text": "",
            }
        except Exception as exc:  # pragma: no cover
            return {
                "ok": False,
                "reason": f"completion_error: {exc}",
                "model": resolved_model,
                "text": "",
            }

    @staticmethod
    def _call_with_hard_timeout(completion_fn, kwargs: dict[str, Any], timeout_seconds: float):
        output: dict[str, Any] = {"response": None, "error": None}

        def _target() -> None:
            try:
                output["response"] = completion_fn(**kwargs)
            except Exception as exc:  # pragma: no cover
                output["error"] = exc

        thread = threading.Thread(target=_target, daemon=True)
        thread.start()
        thread.join(timeout_seconds)
        if thread.is_alive():
            raise TimeoutError(f"LLM request exceeded {timeout_seconds:.1f}s hard timeout")
        if output["error"] is not None:
            raise output["error"]
        return output["response"]

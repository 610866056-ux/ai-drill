from collections.abc import Callable
from typing import Any

from packages.config.settings import Settings


class WorkflowTracer:
    def run_step(self, step_name: str, payload: dict[str, Any], fn: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        return fn()

    def finish(self, output: dict[str, Any]) -> None:
        return None


class LangfuseWorkflowTracer(WorkflowTracer):
    def __init__(self, settings: Settings, workflow_name: str, input_payload: dict[str, Any]):
        self._enabled = False
        self._client = None
        self._trace = None
        try:
            from langfuse import Langfuse

            self._client = Langfuse(
                public_key=settings.langfuse_public_key,
                secret_key=settings.langfuse_secret_key,
                host=settings.langfuse_host,
            )
            self._trace = self._client.trace(name=workflow_name, input=input_payload)
            self._enabled = True
        except Exception:
            self._enabled = False
            self._client = None
            self._trace = None

    def run_step(self, step_name: str, payload: dict[str, Any], fn: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        if not self._enabled or self._trace is None:
            return fn()

        span = self._trace.span(name=step_name, input=payload)
        try:
            output = fn()
            span.end(output=_compact_for_trace(output))
            return output
        except Exception as exc:
            span.end(output={"error": str(exc)})
            raise

    def finish(self, output: dict[str, Any]) -> None:
        if not self._enabled or self._trace is None:
            return
        try:
            self._trace.update(output=_compact_for_trace(output))
            self._client.flush()
        except Exception:
            return


def build_workflow_tracer(settings: Settings, workflow_name: str, input_payload: dict[str, Any]) -> WorkflowTracer:
    if settings.langfuse_enabled:
        return LangfuseWorkflowTracer(settings=settings, workflow_name=workflow_name, input_payload=input_payload)
    return WorkflowTracer()


def _compact_for_trace(payload: dict[str, Any]) -> dict[str, Any]:
    compact = dict(payload)
    if "raw_signals" in compact:
        compact["raw_signals"] = f"{len(compact['raw_signals'])} items"
    if "deduped_signals" in compact:
        compact["deduped_signals"] = f"{len(compact['deduped_signals'])} items"
    if "opportunities" in compact:
        compact["opportunities"] = [
            {
                "title": item.get("title", ""),
                "score": item.get("total_score", 0),
            }
            for item in compact["opportunities"][:3]
        ]
    if "generated_brief" in compact:
        compact["generated_brief"] = "markdown_generated"
    if "task_graph" in compact:
        compact["task_graph"] = f"{len(compact['task_graph'])} tasks"
    if "delivery_artifact" in compact and isinstance(compact["delivery_artifact"], dict):
        artifact = compact["delivery_artifact"]
        compact["delivery_artifact"] = {
            "artifact_type": artifact.get("artifact_type"),
            "title": artifact.get("title"),
            "confidence": artifact.get("confidence"),
        }
    if "learning_asset" in compact and isinstance(compact["learning_asset"], dict):
        learning = compact["learning_asset"]
        compact["learning_asset"] = {
            "prompt_key": learning.get("prompt_key"),
            "prompt_version": learning.get("prompt_version"),
            "eval_score": learning.get("eval_score"),
        }
    return compact

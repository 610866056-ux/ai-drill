import json
from typing import Any


def parse_json_dict(text: str) -> dict[str, Any] | None:
    if not text:
        return None

    cleaned = text.strip()
    candidates = [cleaned]

    if "```" in cleaned:
        lines = [line for line in cleaned.splitlines() if not line.strip().startswith("```")]
        candidates.append("\n".join(lines).strip())

    brace_start = cleaned.find("{")
    brace_end = cleaned.rfind("}")
    if brace_start >= 0 and brace_end > brace_start:
        candidates.append(cleaned[brace_start : brace_end + 1])

    for item in candidates:
        try:
            parsed = json.loads(item)
        except Exception:
            continue
        if isinstance(parsed, dict):
            return parsed

    return None

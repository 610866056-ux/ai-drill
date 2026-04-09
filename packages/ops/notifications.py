import json
from datetime import UTC, datetime
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from packages.config.settings import Settings


def notify_event(settings: Settings, event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    webhook_url = settings.ops_webhook_url.strip()
    if not webhook_url:
        return {
            "sent": False,
            "reason": "webhook_not_configured",
            "event_type": event_type,
        }

    envelope = {
        "event_type": event_type,
        "source": "ai-drill",
        "sent_at": datetime.now(UTC).isoformat(),
        "payload": payload,
    }

    body = json.dumps(envelope, ensure_ascii=False).encode("utf-8")
    req = Request(
        webhook_url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(req, timeout=settings.ops_notify_timeout_seconds) as resp:  # nosec B310
            status_code = int(getattr(resp, "status", 200))
            return {
                "sent": 200 <= status_code < 300,
                "status_code": status_code,
                "event_type": event_type,
            }
    except URLError as exc:
        return {
            "sent": False,
            "reason": str(exc),
            "event_type": event_type,
        }
    except Exception as exc:  # pragma: no cover
        return {
            "sent": False,
            "reason": str(exc),
            "event_type": event_type,
        }

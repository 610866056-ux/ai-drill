from collections import Counter
from datetime import UTC, datetime
from hashlib import sha1
import threading
from typing import Any

from packages.agents.models import MarketSignal
from packages.ingestion.scout_adapters import (
    BaseScoutAdapter,
    HackerNewsApiAdapter,
    RSSFeedAdapter,
    RedditForumAdapter,
)


_SCOUT_LIBRARY: list[dict[str, str]] = [
    {
        "source": "reddit:r/smallbusiness",
        "source_url": "https://www.reddit.com/r/smallbusiness/",
        "source_type": "forum",
        "title": "Owner replies are too slow",
        "text": "Customers complain nobody answers review replies for 5 days and refunds increase.",
        "url": "https://www.reddit.com/r/smallbusiness/example-1",
    },
    {
        "source": "g2_reviews",
        "source_url": "https://www.g2.com/",
        "source_type": "review_site",
        "title": "Pricing page confusion",
        "text": "Buyers cannot map tiers to outcomes and keep asking for manual quote calls.",
        "url": "https://www.g2.com/products/example/reviews#1",
    },
    {
        "source": "indeed_jobs",
        "source_url": "https://www.indeed.com/",
        "source_type": "job_board",
        "title": "Manual monitoring burden",
        "text": "Hiring posts ask for people to manually monitor competitor offers and review changes.",
        "url": "https://www.indeed.com/viewjob?jk=example",
    },
    {
        "source": "reddit:r/marketing",
        "source_url": "https://www.reddit.com/r/marketing/",
        "source_type": "forum",
        "title": "No repeatable review workflow",
        "text": "Teams rely on spreadsheets for follow-up and miss high urgency customer complaints.",
        "url": "https://www.reddit.com/r/marketing/example-2",
    },
    {
        "source": "local_google_reviews",
        "source_url": "https://www.google.com/maps",
        "source_type": "local_reviews",
        "title": "Trust gap from unresolved complaints",
        "text": "Potential customers mention unresolved bad reviews and unclear response ownership.",
        "url": "https://maps.google.com/?cid=example",
    },
    {
        "source": "trustpilot",
        "source_url": "https://www.trustpilot.com/",
        "source_type": "review_site",
        "title": "Slow quote response drives churn",
        "text": "Reviewers say quote response takes too long and they switch to faster competitors.",
        "url": "https://www.trustpilot.com/review/example",
    },
    {
        "source": "reddit:r/SaaS",
        "source_url": "https://www.reddit.com/r/SaaS/",
        "source_type": "forum",
        "title": "Feature bloat hurts onboarding",
        "text": "Teams cannot decide which workflow to start with due to unclear SOP and FAQs.",
        "url": "https://www.reddit.com/r/SaaS/example-3",
    },
]

_TAG_RULES = {
    "urgency": ["urgent", "slow", "delay", "churn", "refund", "lost"],
    "pricing": ["price", "pricing", "quote", "tier", "budget"],
    "manual_ops": ["manual", "spreadsheet", "monitor", "workflow"],
    "decision_confusion": ["cannot decide", "unclear", "confusion", "ownership", "onboarding"],
}


class ScoutAgent:
    def __init__(
        self,
        use_live_sources: bool = True,
        timeout_seconds: float = 1.2,
        adapter_config: dict[str, Any] | None = None,
        adapters: list[BaseScoutAdapter] | None = None,
    ):
        self.use_live_sources = use_live_sources
        self.timeout_seconds = timeout_seconds
        self.adapter_config = adapter_config or {}
        self.adapters = adapters if adapters is not None else self._build_default_adapters()

    def collect(
        self,
        niche: str,
        max_signals: int,
        seed_signals: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        if seed_signals:
            raw_signals = seed_signals
            collection_mode = "seed"
        else:
            raw_signals = self._collect_from_adapters(niche=niche, max_signals=max_signals)
            if not raw_signals:
                raw_signals = _SCOUT_LIBRARY
                collection_mode = "fixture_fallback"
            else:
                collection_mode = "live"

        now_iso = datetime.now(UTC).isoformat()
        signals: list[dict[str, Any]] = []

        deduped = self._dedupe_raw_signals(raw_signals)[:max_signals]
        for idx, raw in enumerate(deduped, start=1):
            text = raw.get("text", "")
            title = raw.get("title", "")
            source = raw.get("source", "unknown_source")
            external_id = raw.get("external_id") or f"sig-{sha1(f'{source}|{title}|{text}'.encode('utf-8')).hexdigest()[:12]}"
            try:
                signal = MarketSignal(
                    external_id=external_id,
                    source=source,
                    source_url=raw.get("source_url", "https://example.com"),
                    source_type=raw.get("source_type", "public_web"),
                    title=title,
                    text=text,
                    url=raw.get("url", "https://example.com"),
                    niche=niche,
                    collected_at=raw.get("collected_at", now_iso),
                    tags=self._extract_tags(f"{title} {text}"),
                    source_metadata={
                        **raw.get("source_metadata", {}),
                        "collection_mode": collection_mode,
                    },
                )
                signals.append(signal.model_dump(mode="json"))
            except Exception:
                continue

        return signals

    def source_breakdown(self, signals: list[dict[str, Any]]) -> dict[str, int]:
        counts = Counter(signal.get("source_type", "unknown") for signal in signals)
        return dict(counts)

    def _extract_tags(self, text: str) -> list[str]:
        lowered = text.lower()
        tags = [tag for tag, keywords in _TAG_RULES.items() if any(keyword in lowered for keyword in keywords)]
        return tags or ["general_pain"]

    def _build_default_adapters(self) -> list[BaseScoutAdapter]:
        config = self.adapter_config
        adapters: list[BaseScoutAdapter] = []
        if config.get("enable_rss_adapter", True):
            adapters.append(RSSFeedAdapter(feed_urls=config.get("rss_urls", [])))
        if config.get("enable_reddit_adapter", True):
            adapters.append(RedditForumAdapter(subreddits=config.get("reddit_subreddits", [])))
        if config.get("enable_hn_api_adapter", True):
            adapters.append(HackerNewsApiAdapter())
        return adapters

    def _collect_from_adapters(self, niche: str, max_signals: int) -> list[dict[str, Any]]:
        if not self.use_live_sources:
            return []
        if not self.adapters:
            return []

        per_adapter = max(2, max_signals // max(1, len(self.adapters)))
        collected: list[dict[str, Any]] = []
        for adapter in self.adapters:
            try:
                items = self._run_adapter_with_timeout(
                    adapter=adapter,
                    niche=niche,
                    limit=per_adapter,
                    timeout_seconds=self.timeout_seconds,
                )
                collected.extend(items)
            except Exception:
                continue
            if len(collected) >= max_signals:
                break
        return collected[:max_signals]

    def _run_adapter_with_timeout(
        self,
        adapter: BaseScoutAdapter,
        niche: str,
        limit: int,
        timeout_seconds: float,
    ) -> list[dict[str, Any]]:
        output: dict[str, list[dict[str, Any]]] = {"items": []}

        def _target() -> None:
            try:
                output["items"] = adapter.fetch(
                    niche=niche,
                    limit=limit,
                    timeout_seconds=timeout_seconds,
                )
            except Exception:
                output["items"] = []

        # Hard timeout guard to prevent slow network calls from blocking the whole workflow.
        thread = threading.Thread(target=_target, daemon=True)
        thread.start()
        thread.join(max(0.8, timeout_seconds * 2.0))
        if thread.is_alive():
            return []
        return output["items"]

    def _dedupe_raw_signals(self, raw_signals: list[dict[str, Any]]) -> list[dict[str, Any]]:
        seen: set[str] = set()
        deduped: list[dict[str, Any]] = []
        for signal in raw_signals:
            title = (signal.get("title") or "").strip().lower()
            url = (signal.get("url") or "").strip().lower()
            key = f"{title}|{url}"
            if key in seen:
                continue
            seen.add(key)
            deduped.append(signal)
        return deduped

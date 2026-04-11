from collections import Counter
from datetime import UTC, datetime
from hashlib import sha1
import re
import threading
import time
from typing import Any

from packages.agents.models import MarketSignal
from packages.ingestion.scout_adapters import (
    BaseScoutAdapter,
    HackerNewsApiAdapter,
    RSSFeedAdapter,
    RedditForumAdapter,
    V2EXHotAdapter,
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

_GENERIC_TOKENS = {
    "the",
    "and",
    "for",
    "with",
    "that",
    "this",
    "from",
    "into",
    "your",
    "niche",
    "market",
    "local",
    "business",
    "本地",
    "市场",
    "行业",
    "企业",
}

_PAIN_KEYWORDS = [
    "slow",
    "delay",
    "refund",
    "churn",
    "manual",
    "unclear",
    "complaint",
    "pricing",
    "quote",
    "bottleneck",
    "risk",
    "owner",
    "workflow",
    "response",
    "confusion",
    "慢",
    "延迟",
    "超时",
    "退款",
    "流失",
    "手工",
    "手动",
    "低效",
    "瓶颈",
    "投诉",
    "差评",
    "评价",
    "回复",
    "报价",
    "定价",
    "不清楚",
    "不知道",
    "混乱",
]

_NICHE_ALIASES: dict[str, list[str]] = {
    "customer": ["客户", "用户"],
    "review": ["评价", "评论", "差评", "反馈"],
    "reviews": ["评价", "评论", "差评", "反馈"],
    "pricing": ["定价", "价格", "报价"],
    "operations": ["运营", "流程", "执行"],
    "local": ["本地", "线下"],
    "business": ["商家", "企业"],
}


class ScoutAgent:
    def __init__(
        self,
        use_live_sources: bool = True,
        strict_live_mode: bool = False,
        timeout_seconds: float = 1.2,
        adapter_config: dict[str, Any] | None = None,
        adapters: list[BaseScoutAdapter] | None = None,
    ):
        self.use_live_sources = use_live_sources
        self.strict_live_mode = strict_live_mode
        self.timeout_seconds = timeout_seconds
        self.adapter_config = adapter_config or {}
        self.adapter_retries = max(0, int(self.adapter_config.get("adapter_retries", 0)))
        self.retry_backoff_seconds = max(0.0, float(self.adapter_config.get("retry_backoff_seconds", 0.0)))
        self.retry_on_empty = bool(self.adapter_config.get("retry_on_empty", False))
        self.min_relevance_score = max(0.0, float(self.adapter_config.get("min_relevance_score", 18.0)))
        self.adapters = adapters if adapters is not None else self._build_default_adapters()
        self._last_collection_report: dict[str, Any] = {}

    def collect(
        self,
        niche: str,
        max_signals: int,
        seed_signals: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        if seed_signals:
            raw_signals = seed_signals
            collection_mode = "seed"
            adapter_diagnostics: list[dict[str, Any]] = []
        else:
            raw_signals, adapter_diagnostics = self._collect_from_adapters(niche=niche, max_signals=max_signals)
            if not raw_signals:
                if self.strict_live_mode and self.use_live_sources:
                    collection_mode = "live_strict_no_data"
                else:
                    raw_signals = _SCOUT_LIBRARY
                    collection_mode = "fixture_fallback"
            else:
                collection_mode = "live"

        now_iso = datetime.now(UTC).isoformat()
        signals: list[dict[str, Any]] = []

        deduped = self._dedupe_raw_signals(raw_signals)
        scored_candidates: list[dict[str, Any]] = []
        for raw in deduped:
            score, reason, matched_keywords = self._score_relevance(niche=niche, raw_signal=raw)
            scored_candidates.append(
                {
                    **raw,
                    "_relevance_score": score,
                    "_relevance_reason": reason,
                    "_matched_keywords": matched_keywords,
                }
            )

        scored_candidates.sort(key=lambda item: float(item.get("_relevance_score", 0.0)), reverse=True)
        filtered_out = [item for item in scored_candidates if float(item.get("_relevance_score", 0.0)) < self.min_relevance_score]
        kept = [item for item in scored_candidates if float(item.get("_relevance_score", 0.0)) >= self.min_relevance_score][:max_signals]

        for raw in kept:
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
                    relevance_score=float(raw.get("_relevance_score", 0.0)),
                    filter_reason=str(raw.get("_relevance_reason", "")),
                    source_metadata={
                        **raw.get("source_metadata", {}),
                        "collection_mode": collection_mode,
                        "matched_keywords": raw.get("_matched_keywords", []),
                    },
                )
                signals.append(signal.model_dump(mode="json"))
            except Exception:
                continue

        success_count = sum(1 for item in adapter_diagnostics if item.get("status") == "success")
        failure_count = sum(1 for item in adapter_diagnostics if item.get("status") in {"error", "timeout"})
        empty_count = sum(1 for item in adapter_diagnostics if item.get("status") == "empty")
        self._last_collection_report = {
            "collection_mode": collection_mode,
            "strict_live_mode": self.strict_live_mode,
            "live_sources_enabled": self.use_live_sources,
            "min_relevance_score": self.min_relevance_score,
            "adapter_retries": self.adapter_retries,
            "retry_backoff_seconds": self.retry_backoff_seconds,
            "retry_on_empty": self.retry_on_empty,
            "adapter_diagnostics": adapter_diagnostics,
            "adapter_success_count": success_count,
            "adapter_failure_count": failure_count,
            "adapter_empty_count": empty_count,
            "adapter_count": len(adapter_diagnostics),
            "live_raw_signal_count": len(raw_signals) if collection_mode == "live" else 0,
            "candidate_signal_count": len(scored_candidates),
            "filtered_out_count": len(filtered_out),
            "kept_signal_count": len(signals),
            "filtered_examples": [
                {
                    "title": item.get("title", ""),
                    "score": round(float(item.get("_relevance_score", 0.0)), 2),
                    "reason": item.get("_relevance_reason", ""),
                }
                for item in filtered_out[:5]
            ],
            "avg_relevance_score": (
                round(sum(float(item.get("_relevance_score", 0.0)) for item in kept) / len(kept), 2)
                if kept
                else 0.0
            ),
            "top_relevance_score": (
                round(max(float(item.get("_relevance_score", 0.0)) for item in kept), 2)
                if kept
                else 0.0
            ),
            "fallback_used": collection_mode == "fixture_fallback",
        }

        return signals

    @property
    def last_collection_report(self) -> dict[str, Any]:
        return dict(self._last_collection_report)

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
        if config.get("enable_v2ex_adapter", True):
            adapters.append(V2EXHotAdapter())
        return adapters

    def _collect_from_adapters(self, niche: str, max_signals: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        if not self.use_live_sources:
            return [], []
        if not self.adapters:
            return [], []

        per_adapter = max(2, max_signals // max(1, len(self.adapters)))
        collected: list[dict[str, Any]] = []
        diagnostics: list[dict[str, Any]] = []
        for adapter in self.adapters:
            try:
                items, error, attempts, timeout_count, error_messages = self._fetch_with_retries(
                    adapter=adapter,
                    niche=niche,
                    limit=per_adapter,
                )
                status = "success" if items else ("empty" if error is None else "error")
                if error == "timeout":
                    status = "timeout"
                diagnostics.append(
                    {
                        "adapter": adapter.name,
                        "source_type": adapter.source_type,
                        "status": status,
                        "item_count": len(items),
                        "error": error,
                        "attempts": attempts,
                        "timeouts": timeout_count,
                        "errors": error_messages,
                    }
                )
                collected.extend(items)
            except Exception:
                diagnostics.append(
                    {
                        "adapter": adapter.name,
                        "source_type": adapter.source_type,
                        "status": "error",
                        "item_count": 0,
                        "error": "unexpected error while collecting adapter output",
                        "attempts": 1,
                        "timeouts": 0,
                        "errors": ["unexpected error while collecting adapter output"],
                    }
                )
                continue
            if len(collected) >= max_signals:
                break
        return collected[:max_signals], diagnostics

    def _fetch_with_retries(
        self,
        adapter: BaseScoutAdapter,
        niche: str,
        limit: int,
    ) -> tuple[list[dict[str, Any]], str | None, int, int, list[str]]:
        max_attempts = max(1, self.adapter_retries + 1)
        timeout_count = 0
        error_messages: list[str] = []
        last_error: str | None = None
        final_items: list[dict[str, Any]] = []
        attempts_made = 0

        for attempt in range(1, max_attempts + 1):
            attempts_made = attempt
            effective_timeout = max(0.8, self.timeout_seconds * (1.0 + (attempt - 1) * 0.35))
            items, error = self._run_adapter_with_timeout(
                adapter=adapter,
                niche=niche,
                limit=limit,
                timeout_seconds=effective_timeout,
            )
            if items:
                return items, None, attempt, timeout_count, error_messages

            if error:
                last_error = error
                error_messages.append(error)
                if error == "timeout":
                    timeout_count += 1
            else:
                last_error = None

            should_retry = bool(error) or self.retry_on_empty
            if attempt < max_attempts and should_retry and self.retry_backoff_seconds > 0:
                time.sleep(self.retry_backoff_seconds)

            if attempt < max_attempts and should_retry:
                continue

            final_items = items
            break

        return final_items, last_error, attempts_made, timeout_count, error_messages

    def _run_adapter_with_timeout(
        self,
        adapter: BaseScoutAdapter,
        niche: str,
        limit: int,
        timeout_seconds: float,
    ) -> tuple[list[dict[str, Any]], str | None]:
        output: dict[str, Any] = {"items": [], "error": None}

        def _target() -> None:
            try:
                output["items"] = adapter.fetch(
                    niche=niche,
                    limit=limit,
                    timeout_seconds=timeout_seconds,
                )
            except Exception as exc:
                output["items"] = []
                output["error"] = f"{type(exc).__name__}: {exc}"

        # Hard timeout guard to prevent slow network calls from blocking the whole workflow.
        thread = threading.Thread(target=_target, daemon=True)
        thread.start()
        thread.join(max(0.8, timeout_seconds * 2.0))
        if thread.is_alive():
            return [], "timeout"
        return output["items"], output["error"]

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

    def _tokenize_niche(self, niche: str) -> list[str]:
        tokens = re.findall(r"[a-zA-Z0-9\u4e00-\u9fff]+", niche.lower())
        base: list[str] = []
        for token in tokens:
            if len(token) < 2 or token in _GENERIC_TOKENS:
                continue
            base.append(token)
            # Lightweight Chinese token expansion for phrases without spaces, e.g. "客户评价".
            if re.fullmatch(r"[\u4e00-\u9fff]+", token) and len(token) >= 4:
                for i in range(0, len(token) - 1):
                    chunk = token[i : i + 2]
                    if chunk and chunk not in _GENERIC_TOKENS:
                        base.append(chunk)
        expanded = list(base)
        for token in base:
            expanded.extend(_NICHE_ALIASES.get(token, []))
        deduped: list[str] = []
        seen: set[str] = set()
        for token in expanded:
            if token in seen:
                continue
            seen.add(token)
            deduped.append(token)
        return deduped

    def _score_relevance(self, niche: str, raw_signal: dict[str, Any]) -> tuple[float, str, list[str]]:
        title = str(raw_signal.get("title", "")).lower()
        text = str(raw_signal.get("text", "")).lower()
        source_type = str(raw_signal.get("source_type", "")).lower()
        niche_tokens = self._tokenize_niche(niche)

        title_hits = [token for token in niche_tokens if token in title]
        text_hits = [token for token in niche_tokens if token in text and token not in title_hits]
        pain_hits = [keyword for keyword in _PAIN_KEYWORDS if keyword in title or keyword in text]

        source_bonus_map = {
            "forum": 8.0,
            "local_forum": 8.0,
            "review_site": 9.0,
            "local_reviews": 10.0,
            "public_api": 7.0,
            "rss": 6.0,
            "job_board": 6.0,
        }
        source_bonus = source_bonus_map.get(source_type, 5.0)

        score = 15.0 + source_bonus
        score += min(28.0, len(title_hits) * 14.0)
        score += min(24.0, len(text_hits) * 8.0)
        score += min(24.0, len(pain_hits) * 6.0)

        if len(title.strip()) < 8:
            score -= 6.0
        if len(text.strip()) < 16:
            score -= 6.0

        clamped = max(0.0, min(100.0, score))
        matched_keywords = (title_hits + text_hits + pain_hits)[:10]
        reason = (
            f"score={round(clamped, 2)} "
            f"title_hits={len(title_hits)} text_hits={len(text_hits)} pain_hits={len(pain_hits)} "
            f"source_bonus={source_bonus}"
        )
        return clamped, reason, matched_keywords

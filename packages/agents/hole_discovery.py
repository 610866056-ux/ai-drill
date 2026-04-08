from collections import defaultdict
from datetime import UTC, datetime


_DEFAULT_SIGNAL_FIXTURES = [
    {
        "source": "reddit:r/smallbusiness",
        "source_url": "https://www.reddit.com/r/smallbusiness/",
        "title": "Owner replies are too slow",
        "text": "Customers complain nobody answers review replies for 5 days and refunds increase.",
        "url": "https://www.reddit.com/r/smallbusiness/example-1",
    },
    {
        "source": "g2_reviews",
        "source_url": "https://www.g2.com/",
        "title": "Pricing page confusion",
        "text": "Buyers cannot map tiers to outcomes and keep asking for manual quote calls.",
        "url": "https://www.g2.com/products/example/reviews#1",
    },
    {
        "source": "indeed_jobs",
        "source_url": "https://www.indeed.com/",
        "title": "Manual monitoring burden",
        "text": "Hiring posts ask for people to manually monitor competitor offers and review changes.",
        "url": "https://www.indeed.com/viewjob?jk=example",
    },
    {
        "source": "reddit:r/marketing",
        "source_url": "https://www.reddit.com/r/marketing/",
        "title": "No repeatable review workflow",
        "text": "Teams rely on spreadsheets for follow-up and miss high urgency customer complaints.",
        "url": "https://www.reddit.com/r/marketing/example-2",
    },
    {
        "source": "local_google_reviews",
        "source_url": "https://www.google.com/maps",
        "title": "Trust gap from unresolved complaints",
        "text": "Potential customers mention unresolved bad reviews and unclear response ownership.",
        "url": "https://maps.google.com/?cid=example",
    },
]

_CLUSTER_RULES = {
    "response_latency": {
        "label": "Slow Review Response Loop",
        "keywords": ["slow", "days", "unresolved", "nobody answers", "urgency"],
    },
    "pricing_confusion": {
        "label": "Pricing and Packaging Confusion",
        "keywords": ["price", "pricing", "tier", "quote", "expensive", "budget"],
    },
    "manual_ops": {
        "label": "Manual Competitive Intelligence Load",
        "keywords": ["manual", "spreadsheet", "monitor", "follow-up", "workflow"],
    },
}


def collect_market_signals(
    niche: str,
    max_signals: int,
    seed_signals: list[dict] | None = None,
) -> list[dict]:
    raw = seed_signals or _DEFAULT_SIGNAL_FIXTURES
    clipped = raw[:max_signals]
    now_iso = datetime.now(UTC).isoformat()
    return [
        {
            **signal,
            "external_id": signal.get("external_id") or f"sig-{idx + 1}",
            "niche": niche,
            "collected_at": now_iso,
        }
        for idx, signal in enumerate(clipped)
    ]


def cluster_signal_items(signals: list[dict]) -> list[dict]:
    grouped: dict[str, list[dict]] = defaultdict(list)

    for signal in signals:
        text = f"{signal.get('title', '')} {signal.get('text', '')}".lower()
        matched_key = "other"
        for cluster_key, rule in _CLUSTER_RULES.items():
            if any(keyword in text for keyword in rule["keywords"]):
                matched_key = cluster_key
                break
        grouped[matched_key].append(signal)

    clusters: list[dict] = []
    for cluster_key, cluster_signals in grouped.items():
        label = _CLUSTER_RULES.get(cluster_key, {}).get("label", "General Market Friction")
        summary = _build_cluster_summary(label, cluster_signals)
        clusters.append(
            {
                "cluster_key": cluster_key,
                "label": label,
                "pain_summary": summary,
                "signal_count": len(cluster_signals),
                "evidence": [
                    {
                        "title": signal.get("title", ""),
                        "snippet": signal.get("text", "")[:220],
                        "url": signal.get("url", ""),
                    }
                    for signal in cluster_signals
                ],
            }
        )

    return sorted(clusters, key=lambda c: c["signal_count"], reverse=True)


def score_clusters_for_opportunities(niche: str, clusters: list[dict]) -> list[dict]:
    ranked: list[dict] = []
    for cluster in clusters:
        evidence_text = " ".join(item.get("snippet", "") for item in cluster["evidence"]).lower()
        frequency = min(cluster["signal_count"] * 14, 35)
        urgency = _keyword_score(evidence_text, ["urgent", "refund", "churn", "lost", "unresolved"], cap=20)
        willingness_to_pay = _keyword_score(
            evidence_text,
            ["price", "quote", "expensive", "budget", "revenue", "conversion"],
            cap=20,
        )
        simplicity_penalty = _keyword_score(
            evidence_text,
            ["multi-team", "legacy", "compliance", "migration", "integration"],
            cap=10,
        )
        repeatability = min(cluster["signal_count"] * 8, 25)
        delivery_simplicity = max(8, 18 - simplicity_penalty)
        total = min(100.0, frequency + urgency + willingness_to_pay + repeatability + delivery_simplicity)

        ranked.append(
            {
                "cluster_key": cluster["cluster_key"],
                "title": f"{cluster['label']} Sprint for {niche}",
                "pain_statement": cluster["pain_summary"],
                "promise": "Cut decision lag and publish one operator-ready action pack in 7 days.",
                "total_score": round(total, 2),
                "score_components": {
                    "frequency": frequency,
                    "urgency": urgency,
                    "willingness_to_pay": willingness_to_pay,
                    "repeatability": repeatability,
                    "delivery_simplicity": delivery_simplicity,
                },
                "evidence_count": cluster["signal_count"],
            }
        )

    return sorted(ranked, key=lambda item: item["total_score"], reverse=True)


def _keyword_score(text: str, keywords: list[str], cap: int) -> int:
    hits = sum(1 for keyword in keywords if keyword in text)
    return min(cap, hits * 5)


def _build_cluster_summary(label: str, signals: list[dict]) -> str:
    top_snippets = "; ".join(signal.get("text", "")[:90] for signal in signals[:2])
    return f"{label}: repeated complaints show teams losing time due to inconsistent decisions. {top_snippets}".strip()

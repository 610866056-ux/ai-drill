from datetime import UTC, datetime

from pydantic import BaseModel, Field, HttpUrl


class MarketSignal(BaseModel):
    external_id: str
    source: str
    source_url: HttpUrl
    source_type: str = "public_web"
    title: str
    text: str
    url: HttpUrl
    niche: str
    collected_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    tags: list[str] = Field(default_factory=list)
    relevance_score: float = 0.0
    filter_reason: str = ""
    source_metadata: dict = Field(default_factory=dict)


class ClusterEvidence(BaseModel):
    title: str
    snippet: str
    url: HttpUrl


class PainCluster(BaseModel):
    cluster_key: str
    label: str
    pain_summary: str
    signal_count: int
    evidence: list[ClusterEvidence]
    decision_bottlenecks: list[str] = Field(default_factory=list)


class OpportunityScore(BaseModel):
    cluster_key: str
    title: str
    pain_statement: str
    promise: str
    total_score: float
    score_components: dict[str, float]
    evidence_count: int
    rationale: str


class PricingTier(BaseModel):
    tier_name: str
    price: str
    outcome: str
    delivery_time: str


class OfferDraft(BaseModel):
    opportunity_id: int | None = None
    opportunity_title: str
    niche: str
    offer_name: str
    icp: str
    narrow_use_case: str
    promise: str
    scope: str
    exclusions: str
    cta: str
    pricing_ladder: list[PricingTier]
    landing_page_copy: dict[str, str]
    diagnostic_form: list[dict[str, str]]
    fulfillment_checklist: list[str]


class OutreachMessage(BaseModel):
    step: str
    timing: str
    subject: str
    body: str


class OutreachAsset(BaseModel):
    opportunity_id: int | None = None
    offer_name: str
    channel: str
    lead_profile: str
    personalization_tokens: list[str]
    messages: list[OutreachMessage]
    follow_up_cadence: list[str]


class FulfillmentTask(BaseModel):
    task_id: str
    title: str
    owner: str = "agent"
    expected_output: str


class DeliveryArtifact(BaseModel):
    order_id: int | None = None
    artifact_type: str
    title: str
    summary: str
    sections: list[dict[str, str]]
    checklist: list[str]
    content_markdown: str
    confidence: float = 0.0


class LearningAsset(BaseModel):
    order_id: int | None = None
    deliverable_id: int | None = None
    reusable_template_title: str
    reusable_template_markdown: str
    extracted_checklist: list[str]
    prompt_key: str
    prompt_body: str
    prompt_version: str
    eval_score: float
    eval_notes: str

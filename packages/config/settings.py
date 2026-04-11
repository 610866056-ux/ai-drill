from functools import lru_cache
import os

from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _as_csv(value: str | None, default: list[str]) -> list[str]:
    if value is None:
        return default
    parsed = [item.strip() for item in value.split(",") if item.strip()]
    return parsed or default


class Settings(BaseModel):
    app_name: str = os.getenv("APP_NAME", "ai-drill")
    app_env: str = os.getenv("APP_ENV", "dev")
    app_host: str = os.getenv("APP_HOST", "127.0.0.1")
    app_port: int = int(os.getenv("APP_PORT", "8000"))
    app_base_url: str = os.getenv("APP_BASE_URL", "http://127.0.0.1:8000")

    postgres_host: str = os.getenv("POSTGRES_HOST", "127.0.0.1")
    postgres_port: int = int(os.getenv("POSTGRES_PORT", "5432"))
    postgres_db: str = os.getenv("POSTGRES_DB", "ai_drill")
    postgres_user: str = os.getenv("POSTGRES_USER", "ai_drill")
    postgres_password: str = os.getenv("POSTGRES_PASSWORD", "ai_drill_dev_password")

    qdrant_url: str = os.getenv("QDRANT_URL", "http://127.0.0.1:6333")
    qdrant_api_key: str = os.getenv("QDRANT_API_KEY", "")

    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    litellm_model: str = os.getenv("LITELLM_MODEL", "gpt-4o-mini")
    litellm_api_base: str = os.getenv("LITELLM_API_BASE", "")
    litellm_request_timeout_seconds: float = float(os.getenv("LITELLM_REQUEST_TIMEOUT_SECONDS", "25"))
    litellm_max_retries: int = int(os.getenv("LITELLM_MAX_RETRIES", "1"))
    enable_model_routing: bool = _as_bool(os.getenv("ENABLE_MODEL_ROUTING"), False)
    model_route_offer_architect: bool = _as_bool(os.getenv("MODEL_ROUTE_OFFER_ARCHITECT"), True)
    model_route_outreach: bool = _as_bool(os.getenv("MODEL_ROUTE_OUTREACH"), True)
    model_route_delivery: bool = _as_bool(os.getenv("MODEL_ROUTE_DELIVERY"), True)
    model_route_learning: bool = _as_bool(os.getenv("MODEL_ROUTE_LEARNING"), True)

    default_niche: str = os.getenv("DEFAULT_NICHE", "local business customer-review intelligence")
    discovery_max_signals: int = int(os.getenv("DISCOVERY_MAX_SIGNALS", "40"))
    offer_forge_default_channel: str = os.getenv("OFFER_FORGE_DEFAULT_CHANNEL", "email")
    fulfillment_default_artifact_type: str = os.getenv("FULFILLMENT_DEFAULT_ARTIFACT_TYPE", "weekly_market_hole_brief")
    learning_prompt_key: str = os.getenv("LEARNING_PROMPT_KEY", "delivery_agent.fulfillment_markdown")

    dashboard_default_window_days: int = int(os.getenv("DASHBOARD_DEFAULT_WINDOW_DAYS", "7"))
    ops_webhook_url: str = os.getenv("OPS_WEBHOOK_URL", "")
    ops_notify_timeout_seconds: float = float(os.getenv("OPS_NOTIFY_TIMEOUT_SECONDS", "2.5"))
    ops_notify_discovery: bool = _as_bool(os.getenv("OPS_NOTIFY_DISCOVERY"), False)
    ops_notify_offer_forge: bool = _as_bool(os.getenv("OPS_NOTIFY_OFFER_FORGE"), False)
    ops_notify_fulfillment: bool = _as_bool(os.getenv("OPS_NOTIFY_FULFILLMENT"), False)
    ops_notify_improvement: bool = _as_bool(os.getenv("OPS_NOTIFY_IMPROVEMENT"), False)

    improvement_window_days: int = int(os.getenv("IMPROVEMENT_WINDOW_DAYS", "14"))
    improvement_min_eval_score: float = float(os.getenv("IMPROVEMENT_MIN_EVAL_SCORE", "80"))
    improvement_min_samples: int = int(os.getenv("IMPROVEMENT_MIN_SAMPLES", "2"))
    improvement_min_score_lift: float = float(os.getenv("IMPROVEMENT_MIN_SCORE_LIFT", "1.0"))
    improvement_min_sample_coverage: float = float(os.getenv("IMPROVEMENT_MIN_SAMPLE_COVERAGE", "0.6"))
    improvement_max_promotions_per_run: int = int(os.getenv("IMPROVEMENT_MAX_PROMOTIONS_PER_RUN", "3"))
    improvement_auto_rollback_enabled: bool = _as_bool(os.getenv("IMPROVEMENT_AUTO_ROLLBACK_ENABLED"), False)
    improvement_auto_rollback_min_samples: int = int(os.getenv("IMPROVEMENT_AUTO_ROLLBACK_MIN_SAMPLES", "3"))
    improvement_max_allowed_score_drop: float = float(os.getenv("IMPROVEMENT_MAX_ALLOWED_SCORE_DROP", "5.0"))

    scout_use_live_sources: bool = _as_bool(os.getenv("SCOUT_USE_LIVE_SOURCES"), True)
    scout_strict_live_mode: bool = _as_bool(os.getenv("SCOUT_STRICT_LIVE_MODE"), False)
    scout_http_timeout_seconds: float = float(os.getenv("SCOUT_HTTP_TIMEOUT_SECONDS", "1.2"))
    scout_adapter_retries: int = int(os.getenv("SCOUT_ADAPTER_RETRIES", "1"))
    scout_retry_backoff_seconds: float = float(os.getenv("SCOUT_RETRY_BACKOFF_SECONDS", "0.4"))
    scout_retry_on_empty: bool = _as_bool(os.getenv("SCOUT_RETRY_ON_EMPTY"), False)
    scout_enable_rss_adapter: bool = _as_bool(os.getenv("SCOUT_ENABLE_RSS_ADAPTER"), True)
    scout_enable_reddit_adapter: bool = _as_bool(os.getenv("SCOUT_ENABLE_REDDIT_ADAPTER"), True)
    scout_enable_hn_api_adapter: bool = _as_bool(os.getenv("SCOUT_ENABLE_HN_API_ADAPTER"), True)
    scout_enable_v2ex_adapter: bool = _as_bool(os.getenv("SCOUT_ENABLE_V2EX_ADAPTER"), True)
    scout_min_relevance_score: float = float(os.getenv("SCOUT_MIN_RELEVANCE_SCORE", "18"))
    scout_reddit_subreddits: list[str] = _as_csv(
        os.getenv("SCOUT_REDDIT_SUBREDDITS"),
        ["smallbusiness"],
    )
    scout_rss_urls: list[str] = _as_csv(
        os.getenv("SCOUT_RSS_URLS"),
        [
            "https://hnrss.org/frontpage",
            "https://www.v2ex.com/index.xml",
            "https://36kr.com/feed",
            "https://sspai.com/feed",
            "https://www.infoq.cn/feed",
        ],
    )

    judge_weight_frequency: float = float(os.getenv("JUDGE_WEIGHT_FREQUENCY", "0.24"))
    judge_weight_urgency: float = float(os.getenv("JUDGE_WEIGHT_URGENCY", "0.22"))
    judge_weight_willingness_to_pay: float = float(os.getenv("JUDGE_WEIGHT_WILLINGNESS_TO_PAY", "0.22"))
    judge_weight_delivery_simplicity: float = float(os.getenv("JUDGE_WEIGHT_DELIVERY_SIMPLICITY", "0.16"))
    judge_weight_repeatability: float = float(os.getenv("JUDGE_WEIGHT_REPEATABILITY", "0.16"))

    langfuse_public_key: str = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    langfuse_secret_key: str = os.getenv("LANGFUSE_SECRET_KEY", "")
    langfuse_host: str = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

    @property
    def postgres_dsn(self) -> str:
        return (
            "postgresql://"
            f"{self.postgres_user}:{self.postgres_password}@"
            f"{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def langfuse_enabled(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    @property
    def judge_weights(self) -> dict[str, float]:
        return {
            "frequency": self.judge_weight_frequency,
            "urgency": self.judge_weight_urgency,
            "willingness_to_pay": self.judge_weight_willingness_to_pay,
            "delivery_simplicity": self.judge_weight_delivery_simplicity,
            "repeatability": self.judge_weight_repeatability,
        }

    @property
    def scout_adapter_config(self) -> dict:
        return {
            "enable_rss_adapter": self.scout_enable_rss_adapter,
            "enable_reddit_adapter": self.scout_enable_reddit_adapter,
            "enable_hn_api_adapter": self.scout_enable_hn_api_adapter,
            "enable_v2ex_adapter": self.scout_enable_v2ex_adapter,
            "reddit_subreddits": self.scout_reddit_subreddits,
            "rss_urls": self.scout_rss_urls,
            "adapter_retries": self.scout_adapter_retries,
            "retry_backoff_seconds": self.scout_retry_backoff_seconds,
            "retry_on_empty": self.scout_retry_on_empty,
            "min_relevance_score": self.scout_min_relevance_score,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()

from packages.db.repository_base import BaseRepository, DatabaseUnavailableError
from packages.db.repository_discovery import DiscoveryRepositoryMixin
from packages.db.repository_fulfillment import FulfillmentRepositoryMixin
from packages.db.repository_improvement import ImprovementRepositoryMixin
from packages.db.repository_metrics import MetricsRepositoryMixin
from packages.db.repository_offer_order import OfferOrderRepositoryMixin


class OpportunityRepository(
    DiscoveryRepositoryMixin,
    OfferOrderRepositoryMixin,
    FulfillmentRepositoryMixin,
    MetricsRepositoryMixin,
    ImprovementRepositoryMixin,
    BaseRepository,
):
    pass


__all__ = ["DatabaseUnavailableError", "OpportunityRepository"]

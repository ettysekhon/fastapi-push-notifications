from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class DeliveryResult:
    token: str
    success: bool
    ticket_id: str | None = None
    error: str | None = None


@dataclass
class DeliveryBatchResult:
    results: list[DeliveryResult]

    @property
    def success_count(self) -> int:
        return sum(1 for r in self.results if r.success)

    @property
    def failure_count(self) -> int:
        return sum(1 for r in self.results if not r.success)


@dataclass
class DeliveryMessage:
    """Provider-agnostic notification message."""

    tokens: list[str]
    title: str | None = None
    body: str | None = None
    data: dict | None = None
    subtitle: str | None = None
    sound: str | None = "default"
    badge: int | None = None
    priority: str | None = None
    ttl: int | None = None
    channel_id: str | None = None
    category_id: str | None = None
    thread_id: str | None = None
    mutable_content: bool = False
    content_available: bool = False


class DeliveryProvider(ABC):
    """Abstract interface for push notification delivery.

    Implement this to add new providers (Expo, FCM, APNs, etc.).
    """

    @abstractmethod
    async def send_batch(self, message: DeliveryMessage) -> DeliveryBatchResult:
        """Send a notification to a batch of push tokens."""

    @abstractmethod
    async def check_receipts(self, ticket_ids: list[str]) -> dict[str, dict]:
        """Check delivery receipts for previously sent notifications.

        Returns a mapping of ticket_id -> {"status": "ok"|"error", "message": str, ...}.
        """

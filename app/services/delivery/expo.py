import logging
from typing import Any

import httpx

from app.services.delivery.base import (
    DeliveryBatchResult,
    DeliveryMessage,
    DeliveryProvider,
    DeliveryResult,
)

logger = logging.getLogger(__name__)

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
EXPO_RECEIPTS_URL = "https://exp.host/--/api/v2/push/getReceipts"
EXPO_BATCH_SIZE = 100


class ExpoDeliveryProvider(DeliveryProvider):
    """Delivers push notifications via the Expo Push Service."""

    def _build_expo_message(self, token: str, message: DeliveryMessage) -> dict[str, Any]:
        """Build an Expo push message from a DeliveryMessage."""
        msg: dict[str, Any] = {"to": token}

        if message.title is not None:
            msg["title"] = message.title
        if message.body is not None:
            msg["body"] = message.body
        if message.data:
            msg["data"] = message.data
        if message.subtitle is not None:
            msg["subtitle"] = message.subtitle
        if message.sound is not None:
            msg["sound"] = message.sound
        if message.badge is not None:
            msg["badge"] = message.badge
        if message.priority is not None:
            msg["priority"] = message.priority
        if message.ttl is not None:
            msg["ttl"] = message.ttl
        if message.channel_id is not None:
            msg["channelId"] = message.channel_id
        if message.category_id is not None:
            msg["categoryId"] = message.category_id
        if message.thread_id is not None:
            msg["threadId"] = message.thread_id
        if message.mutable_content:
            msg["mutableContent"] = True
        if message.content_available:
            msg["_contentAvailable"] = True

        return msg

    async def send_batch(self, message: DeliveryMessage) -> DeliveryBatchResult:
        messages = [self._build_expo_message(token, message) for token in message.tokens]
        all_results: list[DeliveryResult] = []

        async with httpx.AsyncClient(timeout=30.0) as client:
            for i in range(0, len(messages), EXPO_BATCH_SIZE):
                batch = messages[i : i + EXPO_BATCH_SIZE]
                batch_tokens = message.tokens[i : i + EXPO_BATCH_SIZE]

                try:
                    response = await client.post(
                        EXPO_PUSH_URL,
                        json=batch,
                        headers={
                            "Accept": "application/json",
                            "Content-Type": "application/json",
                        },
                    )
                    response.raise_for_status()
                    resp_data = response.json().get("data", [])

                    for token, ticket in zip(batch_tokens, resp_data):
                        status = ticket.get("status")
                        all_results.append(
                            DeliveryResult(
                                token=token,
                                success=status == "ok",
                                ticket_id=ticket.get("id"),
                                error=ticket.get("message") if status == "error" else None,
                            )
                        )
                except httpx.HTTPError as e:
                    logger.error("Expo push request failed: %s", e)
                    for token in batch_tokens:
                        all_results.append(
                            DeliveryResult(token=token, success=False, error=str(e))
                        )

        return DeliveryBatchResult(results=all_results)

    async def check_receipts(self, ticket_ids: list[str]) -> dict[str, dict]:
        if not ticket_ids:
            return {}

        receipts: dict[str, dict] = {}

        async with httpx.AsyncClient(timeout=30.0) as client:
            for i in range(0, len(ticket_ids), EXPO_BATCH_SIZE):
                batch = ticket_ids[i : i + EXPO_BATCH_SIZE]
                try:
                    response = await client.post(
                        EXPO_RECEIPTS_URL,
                        json={"ids": batch},
                        headers={
                            "Accept": "application/json",
                            "Content-Type": "application/json",
                        },
                    )
                    response.raise_for_status()
                    data = response.json().get("data", {})
                    receipts.update(data)
                except httpx.HTTPError as e:
                    logger.error("Expo receipt check failed: %s", e)

        return receipts

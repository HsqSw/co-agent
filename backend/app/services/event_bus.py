import json
from typing import Any

import redis.asyncio as redis

from ..config import settings


class EventBus:
    def __init__(self) -> None:
        self.redis = redis.from_url(settings.redis_url, decode_responses=True)
        self.stream_key = settings.stream_key

    async def publish(self, topic: str, payload: dict[str, Any]) -> str:
        """Durable event transport (Streams) + optional realtime broadcast (PubSub).

        - Streams: stored under settings.stream_key, fields {topic, payload}
        - PubSub: broadcast a full event JSON to a fixed channel `coagent:pubsub:task`
        """
        event = {"topic": topic, "payload": json.dumps(payload)}
        entry_id = await self.redis.xadd(self.stream_key, event, maxlen=10000)

        # Realtime publish is handled by API layer (it includes ts and contract).
        return entry_id

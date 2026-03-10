import json
from typing import Any

import redis.asyncio as redis

from ..config import settings


class EventBus:
    def __init__(self) -> None:
        self.redis = redis.from_url(settings.redis_url, decode_responses=True)
        self.stream_key = settings.stream_key

    async def publish(self, topic: str, payload: dict[str, Any]) -> str:
        event = {"topic": topic, "payload": json.dumps(payload)}
        # Redis Streams as transport
        entry_id = await self.redis.xadd(self.stream_key, event, maxlen=10000)
        # Optional pubsub (realtime)
        await self.redis.publish(f"coagent:pubsub:{topic}", json.dumps(payload))
        return entry_id

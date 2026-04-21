import json
import redis.asyncio as aioredis
from functools import lru_cache
from .config import get_settings

_redis: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        settings = get_settings()
        _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    return _redis


async def publish_to_stream(stream: str, data: dict) -> str:
    r = await get_redis()
    return await r.xadd(stream, {"payload": json.dumps(data)})


async def create_consumer_group(stream: str, group: str) -> None:
    r = await get_redis()
    try:
        await r.xgroup_create(stream, group, id="0", mkstream=True)
    except aioredis.ResponseError as e:
        if "BUSYGROUP" not in str(e):
            raise


async def read_from_stream(
    stream: str,
    group: str,
    consumer: str,
    count: int = 10,
    block_ms: int = 2000,
) -> list[tuple[str, dict]]:
    r = await get_redis()
    results = await r.xreadgroup(
        groupname=group,
        consumername=consumer,
        streams={stream: ">"},
        count=count,
        block=block_ms,
    )
    if not results:
        return []
    messages = []
    for _stream, entries in results:
        for msg_id, fields in entries:
            payload = json.loads(fields.get("payload", "{}"))
            messages.append((msg_id, payload))
    return messages


async def ack_message(stream: str, group: str, msg_id: str) -> None:
    r = await get_redis()
    await r.xack(stream, group, msg_id)

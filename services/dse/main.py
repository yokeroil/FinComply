import asyncio
import json
import logging
import sys

sys.path.insert(0, "/app")

from shared.database import get_session_factory
from shared.redis_client import create_consumer_group, read_from_stream, ack_message, publish_to_stream
from engine import classify_event

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("dse")

STREAM_IN = "fincomply:feedback:parsed"
STREAM_OUT = "fincomply:exceptions:classified"
GROUP = "dse-consumers"
CONSUMER = "dse-1"


async def run():
    await create_consumer_group(STREAM_IN, GROUP)
    factory = get_session_factory()
    log.info("DSE started — consuming %s", STREAM_IN)

    while True:
        messages = await read_from_stream(STREAM_IN, GROUP, CONSUMER, count=20, block_ms=2000)
        for msg_id, payload in messages:
            async with factory() as db:
                try:
                    event = payload if isinstance(payload, dict) else json.loads(payload)
                    exceptions = await classify_event(event, db)
                    await db.commit()
                    for exc in exceptions:
                        await publish_to_stream(STREAM_OUT, {"exception_id": str(exc.id)})
                        log.info("Classified EC-%03d for event %s", exc.exception_class_id, exc.event_id)
                except Exception as e:
                    log.error("Error classifying event: %s", e)
                    await db.rollback()
            await ack_message(STREAM_IN, GROUP, msg_id)


if __name__ == "__main__":
    asyncio.run(run())

import asyncio
import logging
import sys

sys.path.insert(0, "/app")

from shared.database import get_session_factory
from shared.redis_client import create_consumer_group, read_from_stream, ack_message
from loop import run_agent_loop

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("orchestrator")

STREAM_IN = "fincomply:exceptions:classified"
GROUP = "orchestrator-consumers"
CONSUMER = "orchestrator-1"


async def run():
    await create_consumer_group(STREAM_IN, GROUP)
    factory = get_session_factory()
    log.info("Orchestrator started — consuming %s", STREAM_IN)

    while True:
        messages = await read_from_stream(STREAM_IN, GROUP, CONSUMER, count=5, block_ms=2000)
        for msg_id, payload in messages:
            exception_id = payload.get("exception_id")
            if not exception_id:
                await ack_message(STREAM_IN, GROUP, msg_id)
                continue

            log.info("Starting agent loop for exception %s", exception_id)
            async with factory() as db:
                try:
                    await run_agent_loop(exception_id, db)
                except Exception as e:
                    log.error("Agent loop error for %s: %s", exception_id, e)
                    await db.rollback()

            await ack_message(STREAM_IN, GROUP, msg_id)


if __name__ == "__main__":
    asyncio.run(run())

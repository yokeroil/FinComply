import asyncio
import hashlib
import json
import logging
import sys
import time

sys.path.insert(0, "/app")

import paramiko
import boto3
from botocore.exceptions import ClientError
from sqlalchemy import select
from shared.config import get_settings
from shared.database import get_session_factory
from shared.models import FeedbackFile
from shared.redis_client import publish_to_stream

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("ingestion")

STREAM_OUT = "fincomply:feedback:parsed"
PROCESSED_FILES: set[str] = set()


def _get_s3_client(settings):
    return boto3.client(
        "s3",
        endpoint_url=f"http://{settings.minio_endpoint}",
        aws_access_key_id=settings.minio_access_key,
        aws_secret_access_key=settings.minio_secret_key,
        region_name="us-east-1",
    )


def _ensure_bucket(s3, bucket: str) -> None:
    try:
        s3.create_bucket(Bucket=bucket)
        log.info("Created MinIO bucket: %s", bucket)
    except ClientError as e:
        if e.response["Error"]["Code"] not in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
            log.warning("Bucket creation: %s", e)


def _pull_sftp_files(settings) -> list[tuple[str, bytes]]:
    """Return list of (filename, content) from SFTP."""
    files = []
    try:
        transport = paramiko.Transport((settings.sftp_host, settings.sftp_port))
        transport.connect(username=settings.sftp_user, password=settings.sftp_password)
        sftp = paramiko.SFTPClient.from_transport(transport)
        for entry in sftp.listdir_attr(settings.sftp_path):
            if entry.filename.endswith(".json"):
                path = f"{settings.sftp_path}/{entry.filename}"
                with sftp.open(path, "r") as fh:
                    content = fh.read()
                files.append((entry.filename, content if isinstance(content, bytes) else content.encode()))
        sftp.close()
        transport.close()
    except Exception as e:
        log.error("SFTP error: %s", e)
    return files


async def process_file(filename: str, content: bytes, settings, factory, s3) -> None:
    file_hash = hashlib.sha256(content).hexdigest()
    if file_hash in PROCESSED_FILES:
        return

    async with factory() as db:
        existing = (await db.execute(
            select(FeedbackFile).where(FeedbackFile.file_hash_sha256 == file_hash)
        )).scalar_one_or_none()
        if existing:
            PROCESSED_FILES.add(file_hash)
            return

        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            log.error("JSON parse error in %s: %s", filename, e)
            return

        events = data.get("events", [])
        minio_path = f"feedback/{filename}"
        try:
            s3.put_object(Bucket=settings.minio_bucket, Key=minio_path, Body=content)
        except Exception as e:
            log.warning("MinIO upload failed: %s", e)
            minio_path = None

        ff = FeedbackFile(
            filename=filename,
            file_hash_sha256=file_hash,
            minio_path=minio_path,
            event_count=len(events),
            status="processed",
        )
        db.add(ff)
        await db.commit()

        for event in events:
            await publish_to_stream(STREAM_OUT, event)

        PROCESSED_FILES.add(file_hash)
        log.info("Processed %s — %d events", filename, len(events))


async def run():
    settings = get_settings()
    factory = get_session_factory()
    s3 = _get_s3_client(settings)
    _ensure_bucket(s3, settings.minio_bucket)
    log.info("Ingestion started — polling SFTP every %ds", settings.poll_interval_seconds)

    while True:
        files = _pull_sftp_files(settings)
        for filename, content in files:
            await process_file(filename, content, settings, factory, s3)
        await asyncio.sleep(settings.poll_interval_seconds)


if __name__ == "__main__":
    asyncio.run(run())
